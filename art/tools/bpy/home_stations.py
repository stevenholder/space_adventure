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
glass_dark = paint('Dark window', '2a4152', .2, .4)
brass = paint('Harbour brass', 'c79a45', .35, .8)
hold = paint('Hold red', 'b03a2e', .5, .1)
enamel = paint('Hull enamel', 'e9dcc1', .42, .1)            # smooth, as the station's own hull is
enamel2 = paint('Hull enamel, aged', 'd9cdb4', .5, .1)
cobalt = paint('Hull cobalt', '2458b8', .36, .3)
under = paint('Hull slate', '465464', .45, .35)
recess = paint('Hull recess', '27313a', .6, .3)
radiator = paint('Radiator', '2c363e', .45, .4)
monitor = paint('Monitor', '143642', .25, light=.35)
glyph = paint('Monitor text', '7fdce6', .3, light=1.2)
cabin = paint('Cabin light', 'ffbe62', .3, light=1.6)
vaulted = paint('Vault glass', 'ffd08a', .3, light=.8)
copper = paint('Copper wire', 'b4622e', .35, .8)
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
STYLE = 'compact'           # whose house it is: the shapes that differ ask for it, the finishes are swapped in export()
YARD = 'OUTER QUAY'

# What each of the three calls its pier and its freighter, whose it is and on which side it lies.
SITES = dict(tidemark=dict(style='compact', o=-1, yard='OUTER QUAY', ship='SOUNDING', name='Tidemark'),
             cinderbank=dict(style='league', o=1, yard='TRESTLE YARD', ship='IRON SPAN', name='Cinderbank'),
             ilex=dict(style='assembly', o=-1, yard='EAST PETALS', ship='SEEDVAULT', name='Ilex'))
# The Compact's finishes in the liveries of the other two: name here -> how the other one paints it.
LIVERY = dict(league={
    'Hull enamel': ('Sand enamel', 'cdbb99', .5, .15), 'Hull enamel, aged': ('Sand enamel, aged', 'b39f80', .58, .15),
    'Hull cobalt': ('Hull vermilion', 'b23c25', .42, .3), 'Hull slate': ('Hull graphite', '46433f', .5, .4),
    'Hull recess': ('Hull soot', '2b2725', .65, .3), 'Harbour brass': ('Hoist yellow', 'd9962a', .45, .3),
    'Lamp globe': ('Caged lamp', 'ffb95a', .3, 0, 6), 'Berth beacon': ('Furnace beacon', 'ff9d3c', .3, 0, 9),
    'Coastguard cobalt': dict(name='Vermilion girder', rgb='a83a24', metal=.4, tex='plate', span=8),
    'Cobalt canvas': dict(name='Red sailcloth', rgb='a63a28', tex='cloth'), 'Pale canvas': dict(name='Raw sailcloth', rgb='e0cda6', tex='cloth'),
    'Ivory lining': dict(name='Limewashed lining', rgb='b9a68a', tex='plaster'), 'Ivory plate': dict(name='Sand plate', rgb='cbb894', tex='plate'),
    'Pipe ivory': ('Pipe rust', '8a4a34', .55, .4), 'Rescue orange': ('Case orange', 'e8641c', .5, .05),
    'Marking white': ('Stencil sand', 'ecdcb8', .7), 'Hold red': ('Hold yellow', 'e2a61e', .5, .1),
    'Pool water': ('Red desert', 'c2643c', .7), 'Lane plate': dict(name='Lane plate, sooted', rgb='6d655e', tex='tread'),
    'Warm plaster': dict(name='Kiln plaster', rgb='c3a37e', tex='plaster'), 'Hall floor': dict(name='Hall floor, sooted', rgb='887a6b', rough=.5, tex='slabs', span=5),
    'Bench leather': ('Bench hide', '4c3930', .65), 'Cabin boards': dict(name='Pattern pine', rgb='8f6442', tex='timber')},
  assembly={
    'Hull enamel': ('Hull pearl', 'e9e5da', .34, .1), 'Hull enamel, aged': ('Hull pearl, aged', 'd5d2c4', .42, .1),
    'Hull cobalt': ('Hull jade', '1d6e55', .36, .25), 'Hull slate': ('Hull moss grey', '55625f', .45, .35),
    'Hull recess': ('Hull deep green', '26352f', .6, .3), 'Harbour brass': ('Field bronze', 'b98d4a', .35, .7),
    'Lamp globe': ('Honey lamp', 'ffdc9c', .3, 0, 5), 'Berth beacon': ('Jade beacon', 'bff5dc', .3, 0, 9),
    'Coastguard cobalt': dict(name='Jade shell', rgb='236f58', tex='shell'),
    'Cobalt canvas': dict(name='Jade canvas', rgb='2c6b52', tex='cloth'), 'Pale canvas': dict(name='Field linen', rgb='e8e0c8', tex='cloth'),
    'Ivory lining': dict(name='Pearl lining', rgb='dcd8ca', tex='plaster'), 'Ivory plate': dict(name='Pearl plate', rgb='dedacd', tex='shell'),
    'Pipe ivory': ('Pipe pearl', 'cfd2c8', .5, .3), 'Rescue orange': ('Specimen amber', 'e39a2e', .4, .1),
    'Pool water': ('River jade', '3a9179', .4), 'Harbour steel': dict(name='Graphite frame', rgb='46514f', tex='steel'),
    'Warm plaster': dict(name='Rain plaster', rgb='e9e4d6', tex='plaster'), 'Hall floor': dict(name='Hall floor, pale', rgb='b0b2a8', rough=.5, tex='slabs', span=5),
    'Bench leather': ('Bench moss', '5b7850', .7), 'Cabin boards': dict(name='Oiled decking', rgb='b98a5c', tex='timber')})


def site(home):
    """From here on pieces are the ones of this home: its yard's side, its shapes and its finishes."""
    global O, STYLE, YARD
    at = SITES[home]
    O, STYLE, YARD = at['o'], at['style'], at['yard']
    fk.ALIAS.clear()
    for old, new in LIVERY.get(STYLE, {}).items():
        fk.ALIAS[old] = paint(**new) if isinstance(new, dict) else paint(*new)
    return at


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
    """An outline (x, z) with its upper corners round, from the lower left up and over. The League cuts them off, the
    Assembly makes as much of them as there is room for."""
    if STYLE == 'league':
        r, n = r*1.25, 1
    elif STYLE == 'assembly':
        r, n = min(r*2.2, (x1-x0)/2-.01, z1-z0-.01), 6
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
    """The Compact's paired lamps, indoors: two white globes on brass arms. The League's is one in a cage, the
    Assembly's a ring round a disc."""
    px, py = off(x, y, turn, 0, .06)
    if STYLE == 'league':
        box(px, py, z, .42*s, .12, .9*s, dark, turn, bevel=.03)
        qx, qy = off(x, y, turn, 0, .24*s)
        box(qx, qy, z, .26*s, .22*s, .62*s, globe, turn)
        with fine():
            for k in (-.38, .38):
                box(qx, qy, z+k*s, .4*s, .34*s, .08*s, dark, turn)
            for i in sides:
                for j in (-.02, .4):
                    cx, cy = off(x, y, turn, i*.16*s, j*s)
                    box(cx, cy, z, .04*s, .04*s, .74*s, dark, turn)
        return
    if STYLE == 'assembly':
        a, b = (x, y, z+.1*s), (*off(x, y, turn, 0, 1.), z+.1*s)
        spun(a, b, [(.0, .46*s), (.12, .46*s), (.16, .42*s), (.16, .36*s), (.1, .33*s)], cobalt, 10)
        spun(a, b, [(.06, .32*s), (.14, .27*s), (.18, .14*s), (.19, 0)], globe, 10)
        return
    box(px, py, z, .3*s, .12, .5*s, brass, turn, bevel=.03)
    for k in sides:
        a, b = off(x, y, turn, 0, .3*s), off(x, y, turn, k*.34*s, .42*s)
        with fine():
            bar((x, y, z), (*a, z), .035*s, brass, 4)
            bar((*a, z), (*b, z-.02), .03*s, brass, 4)
        r = .2*s
        lathe(*b, [(r*math.sin(math.pi*i/6), z+.2*s-r*math.cos(math.pi*i/6)) for i in range(7)], globe, 10)
        with fine():
            lathe(*b, [(.09*s, z-.06*s), (.12*s, z+.03*s)], brass, 6)


def emblem(x, y, z, s, turn, color=white):
    """Whose house it is, flat on a wall: the Compact's lintel over an arch, the League's rising slashes, the Assembly's
    ring round a dot."""
    if STYLE == 'compact':
        return fc.arch(x, y, z, s, turn, color)
    o = (math.sin(math.radians(turn)), math.cos(math.radians(turn)), 0)

    def f(pts):
        face([(*off(x, y, turn, a*s, .0), z+b*s) for a, b in pts], color, o)
    if STYLE == 'league':
        for k in sides:
            f([(k*.5+.62, -.9), (k*.5+.08, -.9), (k*.5-.62, .9), (k*.5-.08, .9)])      # rising to the right for who looks at them
        return
    ring = [(math.cos(math.tau*i/24), math.sin(math.tau*i/24)) for i in range(25)]
    for p, q in zip(ring, ring[1:]):
        f([(p[0], p[1]), (q[0], q[1]), (q[0]*.74, q[1]*.74), (p[0]*.74, p[1]*.74)])
    f([(p[0]*.3, p[1]*.3) for p in ring[:-1:2]])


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


def spun(a, b, rings, color, n=16):
    """A round body along a to b: rings are (metres along, radius); a radius of 0 closes it."""
    a, b = Vector(a), Vector(b)
    v = (b-a).normalized()
    p = v.cross(Vector((0, 0, 1)) if abs(v.z) < .9 else Vector((1, 0, 0))).normalized()
    q = v.cross(p)
    pts, faces = [], []
    for t, r in rings:
        pts += [tuple(a+v*t+(p*math.cos(math.tau*i/n)+q*math.sin(math.tau*i/n))*max(r, .001)) for i in range(n)]
    for k in range(len(rings)-1):
        faces += [(k*n+i, k*n+(i+1) % n, (k+1)*n+(i+1) % n, (k+1)*n+i) for i in range(n)]
    fk.shape(pts, faces, color)


def tank(a, b, r, color=enamel, band=cobalt, hard=True):
    """A pressure tank lying from a to b, with its two straps."""
    a, b = Vector(a), Vector(b)
    long, v = (b-a).length, (b-a).normalized()
    c = r*.8
    spun(a, b, [(0, 0), (c*.12, r*.5), (c*.45, r*.86), (c, r), (long-c, r), (long-c*.45, r*.86), (long-c*.12, r*.5), (long, 0)], color)
    for t in (.3, .7):
        spun(a, b, [(long*t-.3, r+.01), (long*t-.3, r+.09), (long*t+.3, r+.09), (long*t+.3, r+.01)], band)
    if hard:
        solid(*((a+b)/2), 1.8*r, long, 1.8*r, math.degrees(math.atan2(v.x, v.y)))


def plating(x, y, z, w, h, turn, color=enamel, t=.2):
    """One panel of the hull, proud of the dark skin behind it, its edges broken."""
    px, py = off(x, y, turn, 0, t/2)
    box(px, py, z, w, t, h, color, turn, bevel=.09)


def extrude(a, b, section, color, caps=True):
    """A closed section (aside, up) drawn from a to b."""
    a, b = Vector(a), Vector(b)
    v = (b-a).normalized()
    r = Vector((v.y, -v.x, 0)).normalized()
    n = len(section)
    pts = [tuple(p+r*i+Vector((0, 0, j))) for p in (a, b) for i, j in section]
    faces = [(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)]
    fk.shape(pts, faces+([tuple(range(n)), tuple(range(n, 2*n))] if caps else []), color, .04)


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
    fk.room(0, 0, W, D, 0, H, recess, lining, north=gates, south=gates, east=e, west=w, t=T, frame=steel)
    for k in sides:
        # a kick band inside, a cobalt one outside
        box(k*(x-T-.05), 0, .55, .12, D-2*T, 1.1, steel) if k*O > 0 else None
        for r in ((-x+1, -LANE/2-1.6), (LANE/2+1.6, x-1)):
            box(sum(r)/2, k*(y-T-.05), .55, r[1]-r[0], .12, 1.1, steel)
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
        if STYLE == 'compact':
            over(q, .35, [(-cx, 10.9), (-cx+1.5, 10.9), (-cx+3.4, 11.7), (cx-3.4, 11.7), (cx-1.5, 10.9), (cx, 10.9), (cx, 12.6), (-cx, 12.6)], blue)
        elif STYLE == 'league':
            truss((-cx, q, 11.95), (cx, q, 11.95), 1.4, .6, 8, blue, .13)
            for s in sides:
                bar((s*(cx-.2), q, 8.8), (s*(cx-2.9), q, 11.2), .17, blue, 6)
        else:
            low = [(cx*math.cos(math.pi*i/14), 10.5+1.8*math.sin(math.pi*i/14)) for i in range(15)]
            over(q, .35, low+[(-cx, 13.), (cx, 13.)], enamel, 0)
            for k in sides:
                over(q+k*.39, .05, low+[(a, b+.32) for a, b in low[::-1]], cobalt, 0)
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
    slab(-x, -y, x, y, H+.6, under, .6, under, blue)
    solid(0, 0, H+.65, W, D, .5)
    skin()
    roof()
    keel()


def over(y, half, pts, color, bevel=.06):
    """A flat piece across the lane: its outline (x, z), as deep as half to each side of y."""
    n = len(pts)
    fk.shape([(a, y+k*half, z) for k in sides for a, z in pts],
             [tuple(range(n)), tuple(range(n, 2*n))]+[(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)], color, bevel)


def braces(s, x, ys, z0=-.4, z1=11.3, skip=()):
    """The League's red trestles against a wall that looks to s*X, one in each bay."""
    for a, b in zip(ys, ys[1:]):
        m = (a+b)/2
        if m in skip:
            continue
        for q in (a, b):
            bar((s*x, q, z0), (s*x, m, z1), .24, cobalt, 6)
        with fine():
            bar((s*x, a+(m-a)*.45, z0+(z1-z0)*.45), (s*x, b+(m-b)*.45, z0+(z1-z0)*.45), .15, cobalt, 5)
            box(s*x, m, z1, .5, 1.1, .7, cobalt, bevel=.06)


def hoop(y, rx, rise, z, deep=1.3, thick=.9, n=20, hard=True):
    """The Assembly's rib over a roof, from eave to eave: pearl with a jade band in it."""
    a = [(rx*math.cos(math.pi*i/n), z+rise*math.sin(math.pi*i/n)) for i in range(n+1)]
    b = [((rx+thick)*math.cos(math.pi*i/n), z+(rise+thick)*math.sin(math.pi*i/n)) for i in range(n+1)]
    for i in range(n):
        for k, (p, q, c, d) in enumerate(((a, b, enamel, deep/2), (0, 0, cobalt, deep/2+.05))):
            if k:                                       # the band is narrower and stands proud
                p = [(u+(v-u)*.3, w+(t-w)*.3) for (u, w), (v, t) in zip(a, b)]
                q = [(u+(v-u)*.7, w+(t-w)*.7) for (u, w), (v, t) in zip(a, b)]
            pts = [(u, y+e*d, w) for e in sides for u, w in (p[i], p[i+1], q[i+1], q[i])]
            fk.shape(pts, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (3, 2, 6, 7)], c)
    if hard:
        for i in range(0, n, 2):
            (u, w), (v, t) = a[i], a[i+2]
            solid((u+v)/2, y, (w+t)/2+thick/2, math.hypot(u-v, w-t), deep, thick, 0, 0, math.degrees(math.atan2(w-t, v-u)))


def skin():
    """The hull outside: dark skin, large panels proud of it, a cobalt belt, ribs that run down under the floor."""
    x, y = W/2, D/2
    bays = [(a+b)/2 for a, b in zip(COLS, COLS[1:])]
    for s in sides:
        turn = 90*s
        inner = s*O < 0
        for i, q in enumerate(bays):
            blind = inner and q in (0, 11)             # no window there
            shade = enamel2 if (i*3+(s > 0)) % 4 == 1 else enamel
            if inner and q == 11:                      # the crew's door, and later the bridge, at 8
                plating(s*x, 14.1, 4.4, 2.6, 8.2, turn, shade)
                plating(s*x, q, 10.2, 9., 3.2, turn, shade)
            elif blind:
                for k in sides:
                    plating(s*x, q+k*2.3, 6., 4.4, 11.4, turn, shade)
            else:
                for k in sides:
                    plating(s*x, q+k*2.3, 3.05, 4.4, 5.5, turn, shade)
                    plating(s*x, q+k*4.3, 8.2, .6, 4.4, turn, enamel)
                with fine():
                    box(s*(x+.32), q, 5.95, .5, 8., .22, under)     # a sill that throws a shadow
            box(s*(x+.16), q, 12.35, .32, 9.2, 1.7, cobalt, bevel=.08)
            with fine():
                for k in (-1, 0, 1):
                    box(s*(x+.34), q+k*3, 12.35, .06, 1.7, .16, amber if k == 0 and i % 3 == 0 else under)
        for q in (-40.2, 40.2):
            plating(s*x, q, 6., 1.5, 11.4, turn, enamel2)
            box(s*(x+.16), q, 12.35, .32, 1.6, 1.7, cobalt, bevel=.08)
        for q in COLS:                                  # the ribs
            fk.shape([(s*(x+a), q+k*b, z) for k in sides for a, b, z in
                      ((-3.4, .5, -4.6), (-1., .6, -4.6), (1.5, .7, -.6), (1.5, .7, 9.6), (.7, .6, 14.4), (0, .6, 14.4), (0, .7, -.9))],
                     [tuple(range(7)), tuple(range(7, 14))]+[(i, (i+1) % 7, (i+1) % 7+7, i+7) for i in range(7)], enamel, .1)
            solid(s*(x+.7), q, 5., 1.6, 1.4, 16.4)
            with fine():
                box(s*(x+1.53), q, 1.6, .08, .9, 2.2, cobalt)
                box(s*(x+1.55), q, 8.6, .12, .3, 1.1, amber if q in (COLS[0], COLS[-1]) else under)
        with fine():
            for z, r in ((.55, .2), (1.05, .13)):
                for a, b in zip(COLS, COLS[1:]):
                    pipe([(s*(x+.5), a-.8, z), (s*(x+.5), b+.8, z)], r, white_pipe if r > .15 else brass, 8)
        if STYLE == 'league':
            braces(s, x+1.35, COLS[::-1], skip=(11,)+((33,) if inner else ()))
    for f in sides:
        turn = 0 if f > 0 else 180
        for s in sides:
            for u, w in ((13.2, 4.2), (17.6, 4.2), (22., 4.2), (26.4, 4.2), (30.3, 3.2)):
                plating(s*u, f*y, 2.6, w, 4.6, turn, enamel2 if u in (17.6, 30.3) else enamel)
            box(s*21.4, f*(y+.2), 7.95, 20., .4, 5.4, cobalt, bevel=.14)      # the board behind the great letters
            box(s*21.4, f*(y+.16), 12.35, 20.6, .32, 1.7, enamel, bevel=.08)
            with fine():
                for z in (5.45, 10.45):
                    box(s*21.4, f*(y+.44), z, 19.2, .1, .12, brass)
                for u in (12.6, 21.4, 30.2):            # lamps that light the board
                    bar((s*u, f*(y+.3), 11.1), (s*u, f*(y+1.3), 11.3), .06, steel, 6)
                    box(s*u, f*(y+1.3), 11.2, 1.6, .3, .16, steel)
                    box(s*u, f*(y+1.3), 11.1, 1.4, .2, .05, warm)
    for i in sides:                                     # corners as thick as a pylon's
        for j in sides:
            box(i*(x+.1), j*(y+.1), 5.2, 2.2, 2.2, 18.6, enamel, bevel=.55)
            solid(i*(x+.1), j*(y+.1), 5.2, 2.2, 2.2, 18.6)
            box(i*(x+.1), j*(y+.1), 12.35, 2.4, 2.4, 1.7, cobalt, bevel=.5)


def roof():
    """A spine over the lane with lit windows, radiators and tanks beside it, and the twin lanterns of the harbour."""
    x, y, z = W/2, D/2, H+.6
    for k in sides:
        extrude((k*(x-1.1), -y-.6, z), (k*(x-1.1), y+.6, z), [(-1.5, 0), (1.5, 0), (1.5, .8), (.7, 1.6), (-1.5, 1.6)] if k > 0 else
                [(-1.5, 0), (1.5, 0), (1.5, 1.6), (-.7, 1.6), (-1.5, .8)], enamel)
        solid(k*(x-1), 0, z+.8, 3., D+1, 1.6)
        box(0, k*(y-.6), z+.7, W-5, 1.6, 1.4, enamel, bevel=.3)
        solid(0, k*(y-.6), z+.7, W-5, 1.6, 1.4)
    # the spine
    solid(0, 0, z+1.9, 17., 72, 3.8)
    if STYLE == 'league':
        saw(9.5, 36, z, 9)
    elif STYLE == 'assembly':
        vault((0, -36, z), (0, 36, z), 9.5, 4.8, 9)
        for q in COLS[::2]:
            hoop(q, W/2-.6, 9.4, z)
    else:
        extrude((0, -36, z), (0, 36, z), [(-9.5, 0), (9.5, 0), (9.5, 1.), (6.6, 3.9), (-6.6, 3.9), (-9.5, 1.)], enamel)
    for i in range(9) if STYLE == 'compact' else ():
        q = -32+8*i
        box(0, q+4, z+2.05, 19.4, .7, 4.3, cobalt if i % 4 == 3 else under, bevel=.2) if i < 8 else None
        for s in sides:                                 # its windows lie on the slope
            box(s*8.13, q, z+2.4, 2.6, 5.2, .16, cabin if (i*5+(s > 0)*2) % 7 not in (1, 4) else recess, 0, 0, s*45)
            with fine():
                for k in (-1.3, 1.3):
                    box(s*8.16, q+k, z+2.44, 2.7, .16, .2, under, 0, 0, s*45)
    for q in (-20, 4, 24) if STYLE == 'compact' else ():
        box(0, q, z+4.4, 5., 6., 1.1, under, bevel=.2)
        solid(0, q, z+4.4, 5., 6., 1.1)
        with fine():
            for k in (-1, 1):
                lathe(0, q+k*1.5, [(1.15, z+4.95), (1.15, z+5.2), (.95, z+5.2), (.95, z+5.05), (0, z+5.05)], steel, 14, False)
    # radiators and tanks
    for s in sides:
        for i, q in enumerate((-32, -21, -10, 1)):
            for k in range(3):
                box(s*(13.2+k*5.2), q, z+1.55, 4.6, 9.4, .22, radiator, 0, 0, s*24)
                with fine():
                    for j in sides:
                        box(s*(13.2+k*5.2), q+j*4.6, z+1.4, 4.7, .16, .4, enamel2, 0, 0, s*24)
                    for j in range(7):
                        box(s*(13.2+k*5.2), q-3.6+j*1.2, z+1.64, 4.4, .08, .14, steel, 0, 0, s*24)
                    bar((s*(13.2+k*5.2), q-4, z), (s*(13.2+k*5.2), q-4, z+1.5), .1, steel, 6)
                    bar((s*(13.2+k*5.2), q+4, z), (s*(13.2+k*5.2), q+4, z+1.5), .1, steel, 6)
            solid(s*18.4, q, z+1.3, 15.4, 9.6, 2.6)
            with fine():
                pipe([(s*11., q-4.6, z+.35), (s*26.5, q-4.6, z+.35)], .17, white_pipe, 8)
        for k in range(3):
            a = 13.4+k*5.2
            tank((s*a, 9.5, z+2.4), (s*a, 21.5, z+2.4), 2.1)
            for q in (12, 19):
                box(s*a, q, z+.5, 3., .8, 1., under)
        with fine():
            pipe([(s*11.2, 22.4, z+.6), (s*26, 22.4, z+.6)], .22, brass, 8)
        # the watch's cabin on one side, a mast on the other
    a = out(20)
    tier(a, 31, z, z+3.6, 13, 10, 11, 8, enamel, bevel=.2, hard=False)
    solid(a, 31, z+1.8, 12, 9, 3.6)
    box(a, 31, z+4., 12, 9, .8, cobalt, bevel=.2)
    for t, w in ((0, 4), (180, 4), (90, 3), (270, 3)):
        for i in range(w):
            hx, hy = off(a, 31, t, (i-(w-1)/2)*2.4, (4.42 if t % 180 == 0 else 5.92))
            box(hx, hy, z+2.1, 1.8, .12, 1.4, cabin if (i+t//90) % 3 else recess, t, -15.5)
    if STYLE == 'league':                               # the furnace that heats the yard
        for q, h in ((33.4, 9.), (28.6, 7.)):
            lathe(out(-26), q, [(1.7, z), (1.5, z+1.2), (1.1, z+1.6), (.95, z+h)], under, 14)
            for t in (.35, .7, .98):
                lathe(out(-26), q, [(1.25, z+h*t), (1.25, z+h*t+.35)], cobalt, 14, False)
            lathe(out(-26), q, [(.8, z+h), (.8, z+h+.06)], cabin, 10, False)
            solid(out(-26), q, z+h/2, 2., 2., h)
    fc.mast(out(-20), 31, z, 9., True)
    solid(out(-20), 31, z+3, 1.6, 1.6, 6)
    for i in sides:
        for j in sides:
            fc.lamps(i*(x-1.2), j*(y-1.3), z+1.4, 0, 1.7 if j < 0 else 1.3)


def saw(half, long, z, teeth, along=False):
    """A sawtooth roof over 2 half by 2 long, its teeth one behind the other along Y (or, along, X); glazed on the steep side."""
    t = 2*long/teeth
    def put(a, b, c):
        return (b, a, c) if along else (a, b, c)
    for i in range(teeth):
        q = -long+i*t
        sec = [(q, z), (q+t, z), (q+t, z+.7), (q+.9, z+4.1), (q+.2, z+4.1), (q, z+.7)]
        fk.shape([put(k*half, a, b) for k in sides for a, b in sec],
                 [tuple(range(6)), tuple(range(6, 12))]+[(j, (j+1) % 6, (j+1) % 6+6, j+6) for j in range(6)], enamel if i % 2 else enamel2, .05)
        n = round(half/1.6)
        for j in range(n):                              # the panes of the steep side
            a = -half+(j+.5)*2*half/n
            c = cabin if (i*5+j*3) % 7 not in (2, 5) else glass_dark
            box(*put(a, q+.02, z+2.4), *((.16, 2*half/n-.5) if along else (2*half/n-.5, .16)), 2.7, c)
        for k in sides:                                 # red gables
            fk.shape([put(k*(half+e), a, b) for e in (.02, .2) for a, b in ((q+.1, z+.2), (q+t-.1, z+.2), (q+t-.1, z+.55), (q+.8, z+3.95), (q+.3, z+3.95))],
                     [tuple(range(5)), tuple(range(5, 10))]+[(j, (j+1) % 5, (j+1) % 5+5, j+5) for j in range(5)], cobalt)
        with fine():
            for k in (-.5, .5):
                box(*put(k*half, q+t*.6, z+2.35), *((t*.5, .5) if along else (.5, t*.5)), .5, under)


def vault(a, b, half, high, n):
    """A glass barrel over a hall, lit from inside, between pearl ribs with a jade line."""
    a, b = Vector(a), Vector(b)
    v = b-a
    def arc(k, m=18):
        return [(half*k*math.cos(math.pi*i/m), high*k*math.sin(math.pi*i/m)) for i in range(m+1)]
    extrude(a, b, [(-half-.5, 0), (half+.5, 0), (half+.5, .7), (-half-.5, .7)], enamel)
    r = Vector((v.y, -v.x, 0)).normalized()
    for i in range(n):
        p, q = a+v*(i+.12)/n, a+v*(i+.88)/n
        ring = arc(1.)
        for j in range(18):
            face([tuple(o+r*u+Vector((0, 0, w))) for o, (u, w) in ((p, ring[j]), (q, ring[j]), (q, ring[j+1]), (p, ring[j+1]))],
                 vaulted if (i*3+j//3) % 7 else glass_dark, r*ring[j][0]+Vector((0, 0, .1+ring[j][1])))
        with fine():
            for j in (3, 6, 9, 12, 15):
                bar(tuple(p+r*ring[j][0]*1.01+Vector((0, 0, ring[j][1]*1.01))), tuple(q+r*ring[j][0]*1.01+Vector((0, 0, ring[j][1]*1.01))), .1, under, 5)
    for i in range(n+1):
        m = a+v*i/n
        d = v.normalized()*(v.length/n*.13)
        extrude(m-d, m+d, arc(1.05), cobalt if i % 3 == 0 else enamel)


def keel():
    """Under the floor: a keel along the lane, its outriggers and the ballast tanks between them."""
    y = D/2
    extrude((0, -y+3, -4.2), (0, y-3, -4.2), [(-9, 0), (9, 0), (9, -2.2), (5, -5.6), (-5, -5.6), (-9, -2.2)], enamel)
    solid(0, 0, -6.8, 17., D-6, 5.2)
    extrude((0, -y+6, -9.8), (0, y-6, -9.8), [(-3.2, 0), (3.2, 0), (2.2, -1.5), (-2.2, -1.5)], cobalt)
    for i, q in enumerate(COLS):
        box(0, q, -6.6, 18.6, 1.1, 4.8, under, bevel=.25)
        for s in sides:
            beam((s*8.5, q, -5.4), (s*27, q, -4.7), 1.1, .7, under)
            bar((s*8.8, q, -7.6), (s*24, q, -5.2), .26, steel, 8)
    for s in sides:
        for i, q in enumerate((33, 11, -11, -33)):
            tank((s*16.5, q-4.6, -7.2), (s*16.5, q+4.6, -7.2), 1.75, enamel if i % 2 else enamel2)
            tank((s*21.6, q-4.2, -6.6), (s*21.6, q+4.2, -6.6), 1.3, enamel2, under, hard=False)
        with fine():
            pipe([(s*18.9, 37, -5.6), (s*18.9, -37, -5.6)], .28, brass, 8)
            for q in (22, 0, -22):
                box(s*18, q, -4.9, 6., 6., .5, radiator, bevel=.05)
    for i in range(7):
        with fine():
            box(0, -33+i*11, -11.4, 1.6, 3.4, .14, cabin)


def mouth(f, title, board):
    """What stands round one end's opening, outside and in. f: +1 the shuttle's, -1 the freighter's."""
    y = f*D/2
    portal(y+f*.55, 1.1, (LANE/2, CLEAR, .001), (LANE/2+2.6, CLEAR+2.3, 2.2), cobalt)
    portal(y+f*1.12, .06, (LANE/2+.45, CLEAR+.45, .4), (LANE/2+.75, CLEAR+.75, .6), amber)
    portal(y-f*(T+.3), .5, (LANE/2, CLEAR, .001), (LANE/2+1.6, CLEAR+1.5, 1.5), blue)
    for k in sides:
        solid(k*(LANE/2+1.3), y+f*.55, 5.6, 2.6, 1.1, 12.)
        solid(k*(LANE/2+.8), y-f*(T+.3), 5.6, 1.6, .5, 11.2)
    solid(0, y+f*.55, CLEAR+1.1, LANE, 1.1, 2.2)
    turn = 0 if f > 0 else 180
    if STYLE == 'league':                               # its slashes on both jambs, for who comes in
        for k in sides:
            for i in range(5):
                a, z = k*(LANE/2+1.55), 1.2+i*1.9
                face([(a+q*k, y+f*1.13, z+w) for q, w in ((-.95, 0), (.95, 1.0), (.95, 1.8), (-.95, .8))], white, (0, f, 0))
    elif STYLE == 'assembly':
        for k in sides:
            emblem(*off(0, y+f*1.4, turn, k*8.4, 0), 14.2, .95, turn, cobalt)
    box(0, y+f*.62, 14.2, 19., 1.3, 2.6, enamel, turn, bevel=.3)
    solid(0, y+f*.62, 14.75, 19., 1.3, 1.5)
    letters(title, 0, y+f*1.29, 14.0, 2., turn, cobalt)
    for k, word in zip((1, -1), board):                # as one reads it from out there
        px, py = off(0, y+f*.42, turn, k*21.4, 0)
        letters(word, px, py, 7.75, 4.6, turn, white)
    letters(title, 0, f*(COLS[0]-.37), 11.9, .8, turn+180, white)      # on the last arch, for who comes along the lane
    # the sill in the floor
    box(0, y+f*.7, -.4, LANE+5, 1.5, .8, steel)
    a, b = sorted((y-f*(T+1.5), y-f*(T+.6)))
    stripes(-LANE/2, LANE/2, a, b)


def berth():
    """The freighter's side: the housing of the collar, the clamps' boxes, two beams with fenders and guide lights
    that make the pier 122 m wide for whoever comes alongside. All of it ends 4.5 m short of the ship."""
    y = -D/2-1.1                                       # behind the frame of the mouth, at -42.6
    portal(y-1.7, 3.4, (9., 10.7, .5), (12.4, 13.2, 3.), enamel)
    portal(y-3.44, .1, (9.15, 10.85, .5), (9.7, 11.4, .9), amber)
    portal(y-1.7, .9, (12.3, 13.1, 3.), (12.75, 13.55, 3.2), cobalt)
    box(0, y-1.7, -.7, 24.8, 3.4, 1.3, under, bevel=.1)
    box(0, y-1.7, -.03, LANE+2, 3.4, .04, lane)
    for k in sides:
        solid(k*10.7, y-1.7, 6., 3.4, 3.4, 14.)
        with fine():
            for z in (2.4, 5.4, 8.4):
                box(k*12.6, y-1.7, z, .5, 1.6, 1.1, steel, bevel=.06)
                pipe([(k*12.9, y-.4, z), (k*12.9, y-3., z)], .14, brass, 8)
    solid(0, y-1.7, 12.1, 18., 3.4, 2.4)
    solid(0, y-1.7, -.8, 24.8, 3.4, 1.4)
    for s in sides:
        # the box a clamp slides out of (struct.home.clamp)
        a = s*24
        box(a, y-1.6, 2.4, 6.4, 5.2, 5.4, enamel2, bevel=.4)
        box(a, y-3.9, 2.4, 5.4, .8, 4.4, under, bevel=.15)
        solid(a, y-1.6, 2.4, 6.4, 5.2, 5.4)
        stripes_on(a, y-4.22, 5.35, 5.2, .5)
        # the beam beside the ship
        x0, x1 = s*32.6, s*61.
        m, long = (x0+x1)/2, abs(x1-x0)
        box(m, y-1.4, .2, long, 3., 1.6, under, bevel=.2)
        box(m, y-1.4, 1.05, long-.4, 2.8, .12, grate)
        box(m, y-2.95, .2, long, .2, .7, cobalt)
        solid(m, y-1.4, .2, long, 3., 1.8)
        truss((x0, y-1.4, -2.6), (x1, y-1.4, -2.6), 3.8, 2.4, 9, steel, .15)
        solid(m, y-1.4, -2.6, long, 2.6, 4.)
        bar((s*32.4, y-1.2, 9.5), (s*56, y-1.4, 1.2), .24, steel, 8)
        rail([(x0, y-2.75), (x1, y-2.75)], 1.1, brass, every=2.4, hard=False)
        for i in range(8):                             # one lamp in 3.6 m, amber and white by turns
            box(s*(34.4+i*3.6), y-3.02, .2, 1.6, .14, .36, amber if i % 2 else beacon)
        for i in range(4):                             # fenders
            box(s*(36+i*7.2), y-3.2, -1.7, 2.2, .7, 2.6, recess, bevel=.2)
        # the light at its end
        bx, by = s*61.4, y-1.4
        lathe(bx, by, [(1.6, -1.), (1.6, 1.6), (1.2, 2.2), (1., 9.)], enamel, 14, False)
        lathe(bx, by, [(1.3, 5.), (1.3, 6.4)], cobalt, 14, False)
        lathe(bx, by, [(1.1, 9.), (1.25, 10.), (1.1, 11.2)], beacon, 14)
        lathe(bx, by, [(1.5, 11.2), (1.2, 11.7), (.3, 12.3), (.06, 14.)], cobalt, 14, False)
        solid(bx, by, 5.5, 2.8, 2.8, 13.)


def stripes_on(x, y, z, w, h):
    """Hazard paint on what looks at the freighter."""
    n = round(w/.9)
    for i in range(n):
        a, b = x-w/2+w*i/n, x-w/2+w*(i+.5)/n
        face([(a, y, z-h/2), (b, y, z-h/2), (min(b+h*.6, x+w/2), y, z+h/2), (min(a+h*.6, x+w/2), y, z+h/2)], ochre, (0, -1, 0))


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


def neck(a, b, z=2.):
    """What ties the pier to the station's hull: a shut passage with lit windows in a cage of rings, a girder under it."""
    a, b = Vector((*a, z)), Vector((*b, z))
    v = b-a
    turn, long = math.degrees(math.atan2(v.x, v.y)), v.length
    w, h, c = 3.6, 3.4, 1.3
    extrude(a, b, [(-w+c, -h), (w-c, -h), (w, -h+c), (w, h-c), (w-c, h), (-w+c, h), (-w, h-c), (-w, -h+c)], enamel)
    n = round(long/5.5)
    for i in range(n+1):
        m = a+v*i/n
        extrude(m-v/long*.45, m+v/long*.45, [(p*1.12, q*1.12) for p, q in
                ((-w+c, -h), (w-c, -h), (w, -h+c), (w, h-c), (w-c, h), (-w+c, h), (-w, h-c), (-w, -h+c))], cobalt if i % 2 else under)
    for i in range(n):
        m = a+v*(i+.5)/n
        for k in sides:
            px, py = off(m.x, m.y, turn, k*(w+.03), 0)
            box(px, py, z+.5, .1, long/n-1.9, 1.7, cabin if i % 3 else glass_dark, turn)
            with fine():
                for j in (-1, 0, 1):
                    qx, qy = off(m.x, m.y, turn, k*(w+.06), j*(long/n-1.9)/3)
                    box(qx, qy, z+.5, .14, .14, 1.8, under, turn)
    truss(a-Vector((0, 0, h+1.7)), b-Vector((0, 0, h+1.7)), 3.2, 5.6, n, steel, .24)
    for k in sides:
        d = Vector((*off(0, 0, turn, k*1.2, 0), h+.6))
        pipe([tuple(a+d), tuple(b+d)], .45, white_pipe, 12)
    solid(*((a+b)/2-Vector((0, 0, 1.))), 7.6, long, 10.6, turn)
    for p in (a, b):
        box(*p, 9., 1.6, 9., enamel, turn, bevel=.4)


@piece('Export pier of Tidemark Station, 64 x 86 m: the origin store with a lane 16 m wide and 10 m high from the lift shuttle to the freighter, the berth outside')
def tidemark_pier():
    pier('tidemark', (-30.5, 36.5), (-45.5, 69))


@piece('Export pier of Cinderbank Station: as Tidemark\'s, mirrored, in the League\'s red trestles')
def cinderbank_pier():
    pier('cinderbank', (-30.5, 30.), (-46.5, 79.5), 4.8)      # over the ore boxes on the hull's arm, into its girder


@piece('Export pier of Ilex Station: as Tidemark\'s, in the Assembly\'s pearl shells and jade ribs')
def ilex_pier():
    pier('ilex', (-30.5, 36.5), (-46., 79))


def pier(home, a, b, z=2.):
    """a, b: the neck to the hull, as (u, y)."""
    at = site(home)
    store(at['name'])
    mouth(1, 'HOME LIFT', YARD.split())
    mouth(-1, at['ship'], YARD.split())
    shuttle_arms()
    berth()
    neck((out(a[0]), a[1]), (out(b[0]), b[1]), z)
    with fine():                                       # nobody sees the inside from afar
        marks()
        banks()
        lamps_inside()
        end_wall(1)
        end_wall(-1)
        hold_cage()
        tally()
        heavy_bay()


# ---- inside ---------------------------------------------------------------------------------------------

def room_u(u0, u1, y0, y1, z, h, skin, inn, lane=(), back=(), north=(), south=(), t=.25, frame=None):
    """fk.room between two distances from the lane's middle. Openings give `at` as u (north, south) or y (lane: the wall
    that looks to +u, back: the one that looks to -u)."""
    um, ym = (u0+u1)/2, (y0+y1)/2
    def put(ops, f):
        return [dict(o, at=f(o['at'])) for o in ops]
    e, w = (lane, back) if O > 0 else (back, lane)
    fk.room(out(um), ym, u1-u0, y1-y0, z, h, skin, inn, north=put(north, lambda u: -O*(u-um)), south=put(south, lambda u: O*(u-um)),
            east=put(e, lambda y: y-ym), west=put(w, lambda y: ym-y), t=t, frame=frame)


def slab_u(u0, u1, y0, y1, top, *more, **kw):
    a, b = sorted((out(u0), out(u1)))
    slab(a, y0, b, y1, top, *more, **kw)


def lamps_inside():
    for q in [(a+b)/2 for a, b in zip(COLS, COLS[1:])]:
        lamp_row((-4, 4, -15, 15, -24, 24), (q,), 12.95, 90 if abs(q) > 99 else 0)
    for q in COLS:                                     # the paired lamps: on the arches' feet and on the walls
        for k in sides:
            if k*O < 0 and HEAVY[0] < q < HEAVY[1]:
                continue
            globes(k*(LANE/2+.8), q, 5.6, -90*k, .85)
        for k in sides:
            globes(k*(W/2-T-.4), q, 5.2, -90*k, 1.1)


def banks():
    """The outer side: a berth for each lot between guards a person can take cover behind, racks of gear along the wall,
    the rails of the crane (struct.home.crane)."""
    for b, (zc, name) in enumerate(BANKS):
        for j in sides:
            y = zc+j*5
            for i in range(5):
                u = (12.2, 16, 20, 24, 27.8)[i]
                block(out(u), y, 0, 1.1, .26, 4.9, steel, bevel=.05)
                box(out(u), y, 1.13, .34, 5., .1, ochre, bevel=.03)
                with fine():
                    for k in sides:
                        box(out(u), y+k*2.3, .55, .5, .3, 1.1, cobalt, bevel=.04)
            for i, u in enumerate(SLOTS):
                n = str(i+1+(4 if j < 0 else 0))
                letters_floor(n, out(u), y, 1.7, white)
                box(out(u), y, .004, 2.3, 5.2, .006, grate)
        # its name: over the racks, and on a board one sees from the lane
        box(out(W/2-T-.08), zc, 5.7, .16, 7.6, .85, cobalt, bevel=.03)
        letters(name, out(W/2-T-.18), zc, 5.68, .75, aside(-1), white)
        q = min(COLS, key=lambda c: abs(c-zc))
        a = out(11.3)
        with fine():
            box(a, q, 8.35, 3.4, .1, .1, steel)
        box(a+out(.2), q, 7.4, 3., .16, 1.5, cobalt, bevel=.04)
        for k in sides:
            letters(name, a+out(.2), q+k*.09, 7.38, 1.05, 0 if k > 0 else 180, white)
    for i, q in enumerate((33, 22, 11, 0, -11, -22, -33)):
        gear_rack(out(W/2-T-.75), q, aside(-1), 8.2, i)
    for q in (43/2-6.5, -13):                          # between the banks: a bench, bins, a fork truck
        island(out(20), q, int(q))
    for u in (10.6, 27.6):
        beam((out(u), -D/2+T+.4, 11.15), (out(u), D/2-T-.4, 11.15), .5, .4, ochre)
    for k in sides:
        box(out(19), k*(D/2-T-1.), .5, 5., .7, 1., steel, bevel=.06, hard=True)      # chargers
        with fine():
            for i in range(4):
                box(out(17.2+i*1.2), k*(D/2-T-1.38), .62, .7, .06, .5, monitor if i % 2 else cobalt)


def desk(x, y, z, turn=0, w=1.8):
    """As fc.desk, but one reads something on its screens."""
    fc.desk(x, y, z, turn, w, console=False)
    n = max(1, int(w/1.1))
    with fine():
        for i in range(n):
            a = (i-(n-1)/2)*1.05
            px, py = off(x, y, turn, a, .2)
            box(px, py, z+1.12, .84, .05, .5, dark, turn, bevel=.02)
            box(px, py, z+.83, .1, .1, .16, steel, turn)
            qx, qy = off(px, py, turn, 0, -.03)
            box(qx, qy, z+1.12, .76, .02, .42, monitor, turn)
            for k in range(6):                          # lines of a list
                long = (.5, .34, .58, .42, .26, .5)[(k+i*2) % 6]
                qx, qy = off(px, py, turn, long/2-.33, -.045)
                box(qx, qy, z+1.28-k*.062, long, .01, .022, glyph if k else amber, turn)
            qx, qy = off(x, y, turn, a, -.12)
            box(qx, qy, z+.79, .5, .18, .03, dark, turn)
        qx, qy = off(x, y, turn, w/2-.3, -.1)
        box(qx, qy, z+.8, .22, .3, .04, white, turn+12)


def end_wall(f):
    """The blank walls beside a mouth, inside: the harbour's name, ducts and cable trays, hoses."""
    y, turn = f*(D/2-T), 180 if f > 0 else 0
    for s in sides:
        m = s*21.
        box(m, y-f*.08, 7.2, 17.5, .16, 1.5, cobalt, bevel=.03)
        letters(YARD, m, y-f*.17, 7.16, 1.2, turn, white)
        for z, r in ((9.6, .34), (10.5, .2), (11., .13)):
            pipe([(s*12.2, y-f*.5, z), (s*30.6, y-f*.5, z)], r, white_pipe if r > .15 else brass, 10)
        for i in range(5):
            box(s*(13+i*4.2), y-f*.45, 10.1, .16, .9, 2.4, steel)
        for a, kind in ((13.2, 0), (24.8, 1), (28.4, 0)):
            if kind:
                box(s*a, y-f*.2, 2.6, 2.4, .4, 2.6, enamel2, bevel=.05)              # a switchboard
                for i in range(3):
                    box(s*a-.75+i*.75, y-f*.42, 2.9, .6, .05, 1.5, under, bevel=.02)
                    box(s*a-.75+i*.75, y-f*.45, 3.4, .3, .04, .12, amber if i == 1 else glyph)
            else:
                box(s*a, y-f*.16, 2.2, 1.1, .32, 1.3, hold, bevel=.05)               # a hose
                box(s*a, y-f*.33, 2.2, .8, .04, 1., white)


def gear_rack(x, y, turn, w, seed):
    """Racks of what a store needs itself: reels of wire, slings, nets, bins. No goods: those are the lots."""
    h = 4.9
    def o(a, b):
        return off(x, y, turn, a, b)
    for i in range(4):
        for j in sides:
            box(*o(-w/2+w*i/3, j*.55), h/2, .12, .12, h, blue, turn)
    for k in range(3):
        q = .16+k*1.6
        for j in sides:
            box(*o(0, j*.55), q, w, .08, .16, ochre, turn)
        with fine():
            box(*o(0, 0), q+.05, w-.1, 1., .05, grate, turn)
        for i in range(3):
            c = -w/2+w*(i+.5)/3
            m = (i*3+k*5+seed*2) % 7
            if m in (0, 4):                            # a reel on its side
                a, b = o(c-.62, 0), o(c+.62, 0)
                spun((*a, q+.72), (*b, q+.72), [(0, .1), (0, .62), (.08, .62), (.08, .5), (1.16, .5), (1.16, .62), (1.24, .62), (1.24, .1)], copper, 14)
            elif m in (1, 5):                          # bins
                for t in (-.62, 0, .62):
                    box(*o(c+t, .1), q+.34, .54, .8, .5, cobalt if m == 1 else enamel2, turn)
                    with fine():
                        box(*o(c+t, .51), q+.42, .3, .02, .14, white, turn)
            elif m == 2:                               # folded nets
                for t in range(3):
                    box(*o(c, 0), q+.2+t*.22, 1.9-.12*t, .9, .2, ochre if t % 2 else fc.canvas, turn, bevel=.05)
            elif m == 3:                               # slings on a bar
                with fine():
                    for t in range(6):
                        box(*o(c-.9+t*.36, .1), q+.75, .16, .06, 1.1, (ochre, orange, white)[t % 3], turn)
                box(*o(c, .1), q+1.33, 2.1, .08, .08, steel, turn)
    solid(x, y, h/2, w, 1.2, h, turn)


def island(x, y, seed):
    """What stands in the wide aisle between two banks: bins and a bench, chest high."""
    for k in sides:
        a = x+k*5.2
        box(a, y, .58, 3.4, 1.5, 1.16, enamel2 if k > 0 else under, bevel=.08, hard=True)
        box(a, y, 1.18, 3.5, 1.6, .08, steel, bevel=.02)
        with fine():
            for j in sides:
                for i in range(3):
                    box(a+(i-1)*1.08, y+j*.77, .62, .96, .05, .84, cobalt if k > 0 else steel, bevel=.02)
                    box(a+(i-1)*1.08, y+j*.81, .86, .4, .05, .06, ochre)
            if k > 0:
                box(a-.8, y, 1.32, .9, .5, .2, dark, bevel=.03)
                box(a+.7, y+.2, 1.3, .5, .34, .16, orange, bevel=.03)
            else:
                spun((a-.5, y-.5, 1.52), (a-.5, y+.5, 1.52), [(0, 0), (0, .3), (1, .3), (1, 0)], copper, 12)
    with fine():
        for i in range(5):                             # empty pallets
            box(x, y+.05*(i % 2), .09+i*.16, 1.3, 1.1, .05, fc.wood)
            for k in (-1, 0, 1):
                box(x+k*.55, y+.05*(i % 2), .16+i*.16, .1, 1.1, .09, fc.wood)
    solid(x, y, .45, 1.3, 1.2, .9)


def hold_cage():
    """Where lots wait that are disputed: a red cage at the inner wall, 20 x 24 m, open to the lane."""
    u0, u1, y0, y1 = -30.6, -11., 16.6, 40.
    a, b = out(u0), out(u1)
    def fence(p, q):
        p, q = Vector((*p, 0)), Vector((*q, 0))
        v = q-p
        turn = math.degrees(math.atan2(v.x, v.y))
        m = (p+q)/2
        box(m.x, m.y, .55, .16, v.length, 1.1, hold, turn, bevel=.03)
        n = max(1, round(v.length/2.4))
        for i in range(n+1):
            c = p+v*i/n
            box(c.x, c.y, 1.5, .18, .18, 3., hold, turn)
        for z in (1.2, 2.96):
            box(m.x, m.y, z, .1, v.length, .1, steel, turn)
        with fine():
            k = round(v.length/.4)
            for i in range(1, k):
                c = p+v*i/k
                box(c.x, c.y, 2.05, .035, .035, 1.8, steel, turn)
        solid(m.x, m.y, 1.5, .2, v.length, 3., turn)
    fence((a, y0), (b, y0))
    fence((a, y1), (b, y1))
    fence((b, y0), (b, 29.1))                          # the way in, 7.8 m wide, between two columns
    fence((b, 36.9), (b, y1))
    with fine():
        for q in (29.1, 36.9):
            box(b, q, 3.2, .36, .36, .3, amber, bevel=.04)
    box(b, 33, 3.5, .3, 8.2, .8, hold, bevel=.05)
    solid(b, 33, 3.5, .3, 8.2, .8)
    for k in sides:
        letters('HOLD', b+k*.17, 33, 3.48, .72, 90*k, white)
    # the scale and the inspector's table
    box(out(-20), 28, .05, 5.4, 7.4, .1, steel, bevel=.03)
    frame_mark(out(-20), 28, 5.2, 7.2, ochre, .16, .108)
    block(out(-14.6), 21, 0, 1.15, 2.4, 1., enamel2, 90, bevel=.06)
    with fine():
        box(out(-14.6), 21, 1.4, .1, .9, .5, dark, 0)
        box(out(-14.66), 21, 1.4, .06, .8, .4, monitor, 0)
    fc.bench(out(-25), 38.9, 0, 180, 3.)
    for q in (20, 36):
        block(out(-27), q, 0, 1.2, 3., 1.3, under, bevel=.08)


def tally():
    """The tally clerks' office behind the crew's door, and the controller's room over it with its glass to the lane."""
    u0, u1, y0, y1, h = -31.1, -15.4, 3.4, 12.6, 3.5
    look = window(4.9, 2.4, 1.5, 1.0, pane=clear, bars=2), window(11.1, 2.4, 1.5, 1.0, pane=clear, bars=2)
    room_u(u0, u1, y0, y1, 0, h, enamel, lining, lane=(door(8., 2.2, 2.6), *look),
           back=(door(8., 3.4, 3.2, frame=False),), south=(window(-21, 3., 1.4, 1.1, pane=clear, bars=2),),
           north=(window(-21, 3., 1.4, 1.1, pane=clear, bars=2),), frame=steel)
    slab_u(u0, -13., y0, y1, h+.3, grate, .3, lining, cobalt)
    fc.lintel(out(u1), 8., 2.75, 3.2, aside(1), .55, .3)
    letters('TALLY', out(u1+.32), 8., 3., .42, aside(1), white)
    for q, t in ((4.9, 0), (11.1, 180)):                 # desks under the windows
        desk(out(-17.2), q, 0, aside(1), 2.4)
    for u in (-20.6, -23.6):
        desk(out(u), 11.4, 0, 0, 2.4)
    fc.lockers(out(-27.6), 12.1, 0, 180, 6, cobalt)
    fc.rack(out(-24.6), 4.3, 0, 0, 3.6, 2.3, 4, 3)
    fc.bench(out(-28.6), 4.1, 0, 0, 2.6)
    for u in (-28, -22, -17.5):
        fc.light(out(u), 8, h, 90, 2.6)
    # upstairs
    z = h+.3
    room_u(u0, -18.6, y0, y1, z, 3.3, cobalt, lining, lane=(door(10.9, 1.6, 2.4), window(6.5, 5.2, 1.7, .95, pane=clear, bars=4)),
           south=(window(-25, 8., 1.5, 1.05, pane=clear, bars=5),), north=(window(-25, 8., 1.5, 1.05, pane=clear, bars=5),), frame=steel)
    slab_u(u0, -18.1, y0-.4, y1+.4, z+3.6, under, .3, lining, enamel)
    solid(out(-24.6), 8, z+3.75, 13., 10., .3)
    desk(out(-20.3), 6.5, z, aside(1), 4.6)
    desk(out(-24.5), 4.6, z, 180, 3.4)
    fc.table(out(-26), 9.4, z, 2., 1.)
    fc.lockers(out(-29.4), 12.1, z, 180, 4, enamel2)
    for u in (-22, -28):
        fc.light(out(u), 8, z+3.3, 90, 2.8)
    # the walk in front of it, and the flight up from the side of the heavy bay
    head = stairs(out(-24.6), 2.2, 0, z, aside(1), steel, 1.5, ochre, 'lr', step=grate)
    hu = O*head[0]
    slab_u(hu, -13., 1.4, y0, z, grate, .3, under, ochre)
    rail([(out(hu), 1.45), (out(-13.05), 1.45), (out(-13.05), y1-.05), (out(-18.6), y1-.05)], z, ochre)
    for q in (1.8, 12.2):
        block(out(-13.3), q, 0, h, .3, .3, cobalt)
    globes(out(u1+.02), 3.9, 2.9, aside(1), .8)
    globes(out(u1+.02), 12.1, 2.9, aside(1), .8)


def heavy_bay():
    """The inner side at -22: one heavy piece on its cradle, slid in from the lane over two flush rails."""
    for y in (-35.6, -8.4):                            # chocks at both ends of the cradle's place
        for u in (-15.6, -24.4):
            box(out(u), y, .16, 3., 1.3, .32, steel, bevel=.05)
            box(out(u), y, .72, 2.6, .9, .9, ochre, bevel=.12)
            box(out(u), y, .72, 1.1, .96, .94, dark, bevel=.05)
            solid(out(u), y, .6, 2.6, .9, 1.2)
            stripes(*sorted((out(u-1.3), out(u+1.3))), *sorted((y-.45, y+.45)), z=1.176, step=.7)
    for y in (-29, -22, -15):                          # lashing points at the wall
        block(out(-30.2), y, 0, 1.25, 1., 2.2, under, bevel=.1)
        with fine():
            spun((out(-29.7), y-.35, 1.0), (out(-29.7), y+.35, 1.0), [(0, 0), (0, .24), (.7, .24), (.7, 0)], ochre, 10)
    # the marshal's desk at the lane
    block(out(-11.3), -4.2, 0, 1.15, 1.8, .9, enamel2, bevel=.07)
    with fine():
        box(out(-11.3), -4.2, 1.3, 1.5, .5, .1, dark, 0, 20)
        box(out(-11.3), -4.2, 1.36, 1.3, .36, .06, monitor, 0, 20)
    box(out(-W/2+T+.08), -22, 5.45, .16, 6.4, 1.2, cobalt, bevel=.03)
    letters('HEAVY', out(-W/2+T+.17), -22, 5.42, 1.05, aside(1), white)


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
    letters_floor('HEAVY', out(-20), -22, 2.2, ochre)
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


def sleeve(inner, outer, high, color):
    """One ring of the collar, 2.9 m long. Its origin is on the lane's floor at the housing's lip; it stands back from there."""
    portal(1.45, 2.9, (inner, high, .1), (outer, high+outer-inner, .5), color)
    for y in (.25, 1.05, 1.85, 2.65):
        portal(y, .22, (inner+.02, high+.02, .1), (outer+.05, high+outer-inner+.05, .5), under)
    portal(.06, .12, (inner-.02, high-.02, .1), (outer+.02, high+outer-inner, .5), recess)
    box(0, 1.45, -.16, 2*inner, 2.9, .3, lane)


@piece('Collar of the freighter\'s berth, first ring: slides 2.5 m out towards the ship')
def collar1():
    sleeve(8.5, 8.85, 10.35, enamel2)


@piece('Collar of the freighter\'s berth, second ring with the seal: slides 5 m out and touches the ship')
def collar2():
    sleeve(8.08, 8.42, 10.02, cobalt)
    portal(-.02, .1, (8.1, 10.04, .1), (8.4, 10.36, .4), amber)


@piece('Clamp of the freighter\'s berth: slides 3.5 m out and holds the ship\'s side')
def clamp():
    """Its origin is in the middle of the pad's back when it is in; the arm reaches back into its box."""
    for z in (-1.1, 1.1):
        box(0, 2.1, z, 3.4, 4.2, .9, steel, bevel=.1)
        with fine():
            pipe([(1.9, .3, z), (1.9, 4., z)], .13, brass, 8)
    box(0, -.2, 0, 5., .5, 4.2, ochre, bevel=.14)
    box(0, -.5, 0, 4.5, .24, 3.7, recess, bevel=.08)


@piece('Crane of the pier, its bridge: spans one side of the store and runs along it')
def crane():
    """Its origin is on the floor under its middle; the bridge hangs from two rails at 10.9 m."""
    for y in sides:
        beam((-8.9, y*.75, 10.35), (8.9, y*.75, 10.35), .8, .45, ochre)
    for x in sides:
        box(x*8.5, 0, 10.35, .9, 3.4, .7, ochre, bevel=.08)
        with fine():
            for y in sides:
                box(x*8.5, y*1.3, 10.78, .5, .5, .26, steel)
                box(x*8.1, y*1.74, 10.35, .1, .06, .5, amber)
    with fine():
        bar((-8.2, 1.2, 10.7), (8.2, 1.2, 10.7), .05, dark, 6)
        letters(YARD+'  3 T', 0, .99, 10.33, .5, 0, dark)
        letters(YARD+'  3 T', 0, -.99, 10.33, .5, 180, dark)


@piece('Crane of the pier, its trolley: runs across on the bridge')
def trolley():
    box(0, 0, 10.05, 1.7, 1.1, .5, under, bevel=.08)
    box(0, 0, 9.72, 1.1, .8, .3, steel, bevel=.05)
    with fine():
        spun((-.5, 0, 9.85), (.5, 0, 9.85), [(0, 0), (0, .34), (1, .34), (1, 0)], steel, 12)


@piece('Crane of the pier, its hook with the spreader for a lot: comes down 7 m')
def hook():
    """Its origin is on the floor under it, as the bridge's and the trolley's."""
    with fine():
        for x in sides:
            bar((x*.28, 0, 9.6), (x*.28, 0, 8.7), .035, dark, 5)
    box(0, 0, 8.55, .9, .5, .4, ochre, bevel=.08)
    for x in sides:
        box(x*1.1, 0, 8.25, .16, 4.6, .16, steel)
        for y in sides:
            box(x*1.1, y*2.2, 7.98, .22, .22, .5, ochre, bevel=.04)
    for y in sides:
        box(0, y*1.2, 8.25, 2.3, .16, .16, steel)
        with fine():
            bar((0, y*.15, 8.5), (0, y*1.2, 8.3), .04, dark, 5)


@piece('Cradle for one heavy piece, 11.6 x 23.6 m: it slides along the lane and into the heavy bay')
def cradle():
    """Its origin is on the floor under its middle, its length along the lane. What it carries stands at .75."""
    for x in sides:
        box(x*3.6, 0, .42, 1.5, 23.2, .5, ochre, bevel=.1)
        for i in range(7):
            box(x*3.6, -10.2+i*3.4, .12, .9, 1.1, .24, recess, bevel=.04)
        with fine():
            for i in range(4):
                box(x*5.3, -8.4+i*5.6, .95, .3, .5, .9, orange, bevel=.05)
                bar((x*4.4, -8.4+i*5.6, .7), (x*5.3, -8.4+i*5.6, 1.2), .07, steel, 6)
    for i in range(5):
        box(0, -10.6+i*5.3, .42, 11.6, .8, .46, under, bevel=.08)
    box(0, 0, .69, 6.2, 21.6, .1, grate)
    for y in sides:
        stripes(-5.8, 5.8, *sorted((y*11., y*11.8)), z=.66, step=1.)
        box(0, y*11.4, .4, 11.6, .8, .5, under, bevel=.1)
        with fine():
            for x in sides:
                box(x*5.2, y*11.82, .42, .7, .06, .24, amber)
    solid(0, 0, .37, 11.6, 23.6, .74)


# Those that show a livery, for the other two: tidemark's are struct.home.<part>, theirs struct.home.<home>_<part>.
def _again(home, part):
    f, text = PIECES[part]

    def g():
        site(home)
        f()
    PIECES[f'{home}_{part}'] = (g, f"{text} ({SITES[home]['name']} Station)")


for _home in ('cinderbank', 'ilex'):
    for _part in ('gate', 'crewdoor', 'collar2', 'crane'):
        _again(_home, _part)


# ---- run --------------------------------------------------------------------------------------------------

def main():
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for key in want or PIECES:
        f, text = PIECES[key]
        site('tidemark')                                # unless the piece says whose it is
        f()
        fk.export(key, text, 7400 if key.endswith('_pier') else None)
    fk.done()


if __name__ == '__main__':
    main()
