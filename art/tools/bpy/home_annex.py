"""The public halls of the home stations (docs/WORLDS.md "Stations"): struct.home.<home>_annex, _links and _bridge.

Blender 4.5 -b --python art/tools/bpy/home_annex.py -- [piece ...]      (all, or those named)

In the station's frame the annex stands at (0, 0, -79), the links at (0, 0, -34), the staff bridge at (65, 0, -79). Blender's
+Y is the station's +Z, its X the station's mirrored: `gx` below is always the station's.
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compact_places as cp
import frontier_compact as fc
import frontier_kit as fk
import home_stations as hs
from frontier_kit import (Vector, bar, bay, block, box, door, face, fine, lathe, letters, paint, pipe, sides, slab, solid,
                          tier, wall, window)
from frontier_compact import amber, dark, indoor, lining, ochre, off, orange, steel, warm, white, white_pipe, wood
from home_stations import (beacon, brass, cabin, cobalt, desk, enamel, enamel2, extrude, glass_dark, globes, plating, radiator,
                           recess, spun, tank, truss, under)

fk.kit('home')
fk.SOURCE = 'home_annex.py'
PIECES = {}
W, D, H, TOP = 76., 70., 6.4, 14.     # outside, the rooms' height, and where the deck's air ends: the roof lies over it
tile = paint('Hall floor', '9a9488', .5, tex='slabs', span=5)
planks = paint('Cabin boards', '9c7148', .6, tex='timber')
leather = paint('Bench leather', '7c3b26', .6)
board = paint('Board', '0f2a33', .3, light=.25)
plaster = paint('Warm plaster', 'e8d9ba', tex='plaster')
clear = paint('Hall glass', 'a9cdd2', .06, .1, alpha=.07)
rope = paint('Rope', 'c9b182', .9)
kick = paint('Kick plate', '4f4b48', tex='steel')
honey = paint('Honey', 'e08a1e', .15, .1, light=.25)


def dado():
    """What the walls are clad with at the foot."""
    return dict(compact=planks, league=kick, assembly=enamel2)[hs.STYLE]


def piece(text):
    def put(f):
        PIECES[f.__name__] = (f, text)
        return f
    return put


def arch(x, y, turn, half, high, color=cobalt, deep=.7, thick=.75, hard=True, lamp=True):
    """A round-shouldered arch that one walks through towards turn: clear half to each side and high."""
    a, b = hs.rounded(-half, half, 0, high, .9), hs.rounded(-half-thick, half+thick, 0, high+thick, 1.4)
    n = len(a)
    pts = [(*off(x, y, turn, u, k*deep/2), z) for k in sides for ring in (a, b) for u, z in ring]
    faces = []
    for i in range(n-1):
        faces += [(i, i+1, n+i+1, n+i), (2*n+i, 2*n+i+1, 3*n+i+1, 3*n+i), (i, i+1, 2*n+i+1, 2*n+i), (n+i, n+i+1, 3*n+i+1, 3*n+i)]
    for i in (0, n-1):
        faces.append((i, n+i, 3*n+i, 2*n+i))
    fk.shape(pts, faces, color, .03)
    if hard:
        for k in sides:
            solid(*off(x, y, turn, k*(half+thick/2), 0), high/2, thick, deep, high, turn)
    with fine():
        for k in sides:
            box(*off(x, y, turn, k*(half+thick/2), 0), .25, thick+.12, deep+.12, .5, steel, turn, bevel=.04)
        if lamp:
            for k in sides:
                globes(*off(x, y, turn, k*(half+thick/2), deep/2), 2.9, turn, .75)
                globes(*off(x, y, turn, k*(half+thick/2), -deep/2), 2.9, turn+180, .75)


def side(x, y, turn, long, n, kinds):
    """The hull along one side: n bays between ribs, two storeys. kinds: w a window below, b none, o left open."""
    bw = long/n
    for i in range(n+1):
        a = -long/2+i*bw
        p = lambda q, z: (*off(x, y, turn, a, q), z)
        pts = [(*off(x, y, turn, a+k*.55, q), z) for k in sides for q, z in
               ((-1.5, -4.4), (0, -4.4), (1.5, -.6), (1.5, 9.4), (.7, TOP+.4), (0, TOP+.4), (0, -.9))]
        fk.shape(pts, [tuple(range(7)), tuple(range(7, 14))]+[(j, (j+1) % 7, (j+1) % 7+7, j+7) for j in range(7)], enamel, .09)
        solid(*off(x, y, turn, a, .7), 5., 1.1, 1.6, 18.8, turn)
        with fine():
            box(*p(1.53, 1.6), .7, .08, 2.2, cobalt, turn)
    for i in range(n):
        a, kind = -long/2+(i+.5)*bw, kinds[i]
        shade = enamel2 if (i*3+int(turn/90)) % 4 == 1 else enamel
        w = bw-1.4
        if kind == 'b':
            plating(*off(x, y, turn, a, 0), 3.1, w, 5.6, turn, shade)
        elif kind == 'w':
            plating(*off(x, y, turn, a, 0), .4, w, .7, turn, shade)
            plating(*off(x, y, turn, a, 0), 5.35, w, 1.2, turn, shade)
            with fine():
                box(*off(x, y, turn, a, .3), .85, w, .5, .18, under, turn)
        box(*off(x, y, turn, a, .16), 7., w+.2, .32, 1.5, cobalt, turn, bevel=.08)
        # upstairs: quarters behind small windows
        for z, h in ((8.75, 1.7), (12.6, 2.4)):
            plating(*off(x, y, turn, a, 0), z, w, h, turn, enamel if shade is enamel2 else enamel2 if i % 3 == 0 else enamel)
        m = 3
        for j in range(m):
            c = a+(j-(m-1)/2)*w/m
            on = (i*7+j*3+int(turn)) % 5
            glow = cabin if on in (0, 2, 3) else glass_dark
            if hs.STYLE == 'assembly':                  # portholes
                spun((*off(x, y, turn, c, 0), 10.5), (*off(x, y, turn, c, 1), 10.5), [(.0, .95), (.22, .95), (.26, .8), (.14, .72)], cobalt, 10)
                spun((*off(x, y, turn, c, 0), 10.5), (*off(x, y, turn, c, 1), 10.5), [(.12, .74), (.13, 0)], glow, 10)
            else:
                box(*off(x, y, turn, c, .06), 10.5, w/m-.7, .12, 1.3, glow, turn)
            box(*off(x, y, turn, c-w/m/2, .1), 10.5, .3, .2, 1.7, enamel, turn)
        box(*off(x, y, turn, a+w/2, .1), 10.5, .3, .2, 1.7, enamel, turn)
        if hs.STYLE == 'league':                        # the trestles go on over the quarters
            for k in sides:
                bar((*off(x, y, turn, a+k*(bw/2-.5), .95), 7.9), (*off(x, y, turn, a, .95), 13.9), .2, cobalt, 6)
                with fine():
                    bar((*off(x, y, turn, a+k*(bw/2-.5), 1.), 13.9), (*off(x, y, turn, a, .95), 13.9), .14, cobalt, 5)


def shell(north, south, east, west):
    """Floor, hull walls and what lies over and under them. The openings are fk.room's."""
    x, y = W/2, D/2
    box(0, 0, -.35, W, D, .7, tile)
    solid(0, 0, -2.3, W, D, 1.6)
    tier(0, 0, -4.2, -.7, W-9, D-9, W, D, under, hard=False)
    solid(0, 0, -3.7, W-5, D-5, 1.2)
    fk.room(0, 0, W, D, 0, H, recess, lining, north=north, south=south, east=east, west=west, t=.7, frame=steel)
    slab(-x, -y, x, y, H+.5, under, .5, lining, under)
    fk.room(0, 0, W, D, H+.5, TOP-H-.5, recess, recess, t=.7)          # the storey above is shut
    slab(-x, -y, x, y, TOP+.5, under, .5, under, enamel)
    solid(0, 0, TOP+.55, W, D, .5)
    for i in sides:
        for j in sides:
            box(i*(x-.1), j*(y-.1), 5.2, 2.6, 2.6, 19.2, enamel, bevel=.7)
            solid(i*(x-.1), j*(y-.1), 5.2, 2.6, 2.6, 19.2)
            box(i*(x-.1), j*(y-.1), 7., 2.8, 2.8, 1.5, cobalt, bevel=.6)
            fc.lamps(i*(x-1), j*(y-1), TOP+2., 0, 1.5)
        for a, b, w, d in ((i*(x-.7), 0, 2.2, D-2), (0, i*(y-.7), W-2, 2.2)):
            box(a, b, TOP+1.2, w, d, 1.5, enamel, bevel=.35)
            solid(a, b, TOP+1.2, w, d, 1.5)


def garden(x, y, z, r=9.4, h=8.4):
    """Trees under a dome of glass, over the middle of the hall."""
    lathe(x, y, [(r+.9, z), (r+.9, z+3.2), (r+.2, z+4.4), (r-.3, z+4.4)], enamel, 32, False)
    lathe(x, y, [(r+1., z+2.2), (r+1., z+2.9)], cobalt, 32, False)
    lathe(x, y, [(r-.3, z+4.1), (0, z+4.3)], fc.soil, 24, False)
    dome = [(r*math.cos(math.pi/2*i/6), z+4.4+(h-1)*math.sin(math.pi/2*i/6)) for i in range(7)]
    for i in range(12):
        t = math.tau*i/12
        for (a, b), (c, d) in zip(dome, dome[1:]):
            bar((x+a*math.cos(t), y+a*math.sin(t), b), (x+c*math.cos(t), y+c*math.sin(t), d), .16, enamel, 5)
    for i, k in ((2, .1), (4, .1)):
        lathe(x, y, [(dome[i][0]+k, dome[i][1]-.14), (dome[i][0]+k, dome[i][1]+.14)], cobalt, 24, False)
    lathe(x, y, dome, clear, 24)
    lathe(x, y, [(1., dome[-1][1]-.2), (.8, dome[-1][1]+.7), (.1, dome[-1][1]+2.6)], enamel, 12)
    solid(x, y, z+5.5, 1.6*r, 1.6*r, 11.)
    for i in range(9):
        t, q = math.tau*i/8, 0 if i == 8 else 4.4+1.8*(i % 2)
        tree(x+q*math.cos(t), y+q*math.sin(t), z+4.2, 4.6 if i == 8 else 2.7+.7*(i % 3), i)
    fc.lamps(x, y-2.2, z+5., 0, 1.2)


def tree(x, y, z, h, seed=0):
    bar((x, y, z), (x+.1*h*(-1)**seed*.4, y, z+h*.62), .035*h, wood, 6)
    for i in range(3):
        t = math.tau*i/3+seed
        fc.bush(x+.2*h*math.cos(t), y+.2*h*math.sin(t), z+h*(.46+.12*i), .3*h, 'small', seed+i)


def roof_and_keel():
    z = TOP+.5
    # a lantern of glass over the cross hall, the plant beside it
    solid(0, 0, z+2, 50, 13, 4)
    if hs.STYLE == 'league':
        hs.saw(7, 25, z, 7, True)
    elif hs.STYLE == 'assembly':
        hs.vault((-25, 0, z), (25, 0, z), 6.4, 4., 8)
        garden(0, 0, z)
        for q in (-31, -10.5, 10.5, 31):
            hs.hoop(q, W/2-.6, 7.6, z)
    else:
        extrude((-25, 0, z), (25, 0, z), [(-7, 0), (7, 0), (7, 1.2), (4, 4.2), (-4, 4.2), (-7, 1.2)], enamel)
    for i in range(9) if hs.STYLE == 'compact' else ():
        a = -22+i*5.5
        for s in sides:
            box(a, s*5.56, z+2.75, 4.2, 2.9, .16, cabin if (i*3+(s > 0)) % 4 else glass_dark, 0, -s*45)
        if i < 8:
            box(a+2.75, 0, z+2.2, .7, 13.6, 4.6, cobalt if i % 3 == 1 else under, bevel=.2)
    for s in sides:
        for i in range(4):
            a = -24+i*16
            if (i+(s > 0)) % 2:
                for k in range(3):
                    box(a+(k-1)*4.4, s*20, z+1.5, 4., 11, .2, radiator, 0, 0, 22)
                    with fine():
                        for j in range(8):
                            box(a+(k-1)*4.4, s*20-4.6+j*1.3, z+1.6, 3.8, .08, .12, steel, 0, 0, 22)
                        for j in sides:
                            bar((a+(k-1)*4.4, s*20+j*4.5, z), (a+(k-1)*4.4, s*20+j*4.5, z+1.4), .1, steel, 6)
                solid(a, s*20, z+1.3, 13, 11, 2.6)
            else:
                for k in sides:
                    tank((a+k*2.6, s*14.5, z+2.4), (a+k*2.6, s*25.5, z+2.4), 2.)
                    for j in sides:
                        box(a+k*2.6, s*20+j*3.4, z+.5, 3., .8, 1., under)
    fc.mast(-30, -28, z, 11., True)
    solid(-30, -28, z+3, 1.6, 1.6, 6)
    fc.vent(30, -28, z, 5, 4, 2.2)
    # the keel: a cross under the two ways through the hall
    extrude((0, -D/2+4, -4.2), (0, D/2-4, -4.2), [(-8, 0), (8, 0), (8, -2), (4.5, -5), (-4.5, -5), (-8, -2)], enamel)
    solid(0, 0, -6.6, 15., D-8, 4.8)
    extrude((-W/2+5, 0, -4.2), (W/2-5, 0, -4.2), [(-6, 0), (6, 0), (6, -1.6), (3.5, -3.8), (-3.5, -3.8), (-6, -1.6)], enamel2)
    solid(0, 0, -5.9, W-10, 11, 3.4)
    for q in (-26, -13, 13, 26):
        box(0, q, -6.3, 16.6, 1., 4.4, under, bevel=.25)
        for s in sides:
            bar((s*7.8, q, -7.2), (s*31, q, -4.6), .26, steel, 8)
    for s in sides:
        for q in (-20, 20):
            tank((s*14, q-5, -7.), (s*14, q+5, -7.), 1.8, enamel2)
            tank((s*20, q-4.5, -6.6), (s*20, q+4.5, -6.6), 1.4, enamel, under)
    for i in range(6):
        with fine():
            box(0, -25+i*10, -9.24, 1.6, 3.4, .14, cabin)


def strips(xs, ys, turn=0, w=2.6, z=H):
    for x in xs:
        for y in ys:
            box(x, y, z-.07, w, .5, .14, steel, turn)
            box(x, y, z-.16, w-.16, .34, .05, warm, turn)


def trim(x, y, w, d, gaps=(), low=None, h=.85, band=cobalt, z=4.05):
    """What runs round a room, w by d inside: boards to h, a brass rail, a painted band. gaps: (wall, at, width) with
    wall n s e w and `at` along Blender's X or Y from the room's middle, where boards stop for a door."""
    low = low or dado()
    for key, turn, long, off_ in (('n', 180, w, d/2), ('s', 0, w, d/2), ('e', 90, d, w/2), ('w', 270, d, w/2)):
        px, py = dict(n=(x, y+off_), s=(x, y-off_), e=(x+off_, y), w=(x-off_, y))[key]
        flat = 0 if key in 'ns' else 90
        cuts = sorted((at-g/2, at+g/2) for k, at, g in gaps if k == key)
        a = -long/2
        for lo, hi in cuts+[(long/2, None)]:
            if lo-a > .1:
                m = (a+lo)/2
                q = (px+m, py) if flat == 0 else (px, py+m)
                box(*q, h/2, lo-a, .07, h, low, flat)
                with fine():
                    box(*q, h+.03, lo-a, .13, .07, brass, flat)
            a = hi
        if band:
            box(px, py, z, long, .06, .42, band, flat)
            with fine():
                for k in sides:
                    box(px, py, z+k*.24, long, .08, .05, brass, flat)


def lattice(a, b, h, n):
    """A flat girder of flat iron between two points of one height."""
    a, b = Vector(a), Vector(b)
    m, v, up = (a+b)/2, b-a, Vector((0, 0, h/2))
    turn = math.degrees(math.atan2(v.x, v.y))
    for k in sides:
        box(m.x, m.y, m.z+k*h/2, .3, v.length, .12, cobalt, turn)
    with fine():
        for i in range(n):
            bar(tuple(a+v*i/n+up*(-1)**i), tuple(a+v*(i+1)/n-up*(-1)**i), .07, cobalt, 4)


def beams(x, y, w, ys, color=wood, z=H, h=.42):
    """Under a ceiling: timber with the Compact, red lattice with the League, white bows with light in the coves between
    them with the Assembly."""
    for q in ys:
        if hs.STYLE == 'league':
            lattice((x-w/2, y+q, z-.36), (x+w/2, y+q, z-.36), .62, 10)
        elif hs.STYLE == 'assembly':
            low = [(x+w/2*math.cos(math.pi*i/12), z-1.15+1.*math.sin(math.pi*i/12)) for i in range(13)]
            hs.over(y+q, .2, low+[(x-w/2, z), (x+w/2, z)], enamel, 0)
        else:
            box(x, y+q, z-h/2, w, .34, h, color)
    if hs.STYLE == 'assembly':
        for a, b in zip(ys, ys[1:]):
            for k in sides:
                box(x+k*(w/2-.5), y+(a+b)/2, z-.5, .9, b-a-.7, .08, hs.vaulted, 0, 0, k*40)


def cloth(x, y, z, turn, w=1.5, h=3., color=None):
    """A hanging of the harbour's, with its mark."""
    c = color or fc.flag
    box(*off(x, y, turn, 0, .1), z-h/2, w, .04, h, c, turn)
    with fine():
        bar((*off(x, y, turn, -w/2-.12, .1), z), (*off(x, y, turn, w/2+.12, .1), z), .04, brass, 6)
        box(*off(x, y, turn, 0, .1), z-h+.1, w+.02, .06, .12, fc.canvas, turn)
        mark(*off(x, y, turn, 0, .13), z-h*.42, w*.3, turn)


def mark(x, y, z, s, turn):
    hs.emblem(x, y, z, s, turn)


def chart(x, y, z, turn, w=2.2, h=1.4, seed=0):
    """A framed chart of the coast."""
    box(*off(x, y, turn, 0, .05), z, w, .08, h, wood, turn)
    box(*off(x, y, turn, 0, .1), z, w-.2, .03, h-.2, fc.canvas, turn)
    with fine():
        for i in range(6):
            a, b = (-.4+.16*i+.05*((i*seed) % 3))*w, (.25-.09*((i*3+seed) % 6))*h
            box(*off(x, y, turn, a*.9, .125), z+b*.8, .26*w*.6, .02, .2*h, (fc.sea, cobalt, fc.sea, ochre)[(i+seed) % 4], turn, 0, 20*((i+seed) % 3))


def ware_counter(x, y, turn, w=4.6, seed=0):
    """A chandler's counter: lamps, coils, boxes of blocks and pins on boards."""
    block(x, y, 0, .98, w, .9, cobalt if seed % 2 else enamel2, turn, bevel=.06)
    box(x, y, 1.01, w+.2, 1.1, .08, wood, turn, bevel=.02)
    with fine():
        for i in range(round(w/.8)):
            n = round(w/.8)
            box(*off(x, y, turn, (i-(n-1)/2)*w/n, .47), .52, w/n-.14, .04, .7, planks, turn)
        for i in range(5):
            a = off(x, y, turn, (i-2)*w/5.2, .1*(-1)**i)
            k = (i+seed) % 4
            if hs.STYLE != 'compact':
                ware(*a, k, turn)
            elif k == 0:
                lathe(*a, [(.13, 1.05), (.13, 1.12), (.1, 1.14), (.1, 1.4), (.14, 1.42), (.04, 1.52)], brass, 10)
                lathe(*a, [(.085, 1.16), (.085, 1.38)], hs.globe, 8, False)
            elif k == 1:
                for j in range(3):
                    lathe(*a, [(.16, 1.05+j*.09), (.26, 1.07+j*.09), (.26, 1.11+j*.09), (.16, 1.13+j*.09)], rope, 12, False)
            elif k == 2:
                box(*a, 1.16, .62, .42, .22, orange, turn, bevel=.03)
                box(*a, 1.28, .3, .06, .05, steel, turn)
            else:
                for j in range(3):
                    box(*off(*a, turn, -.2+j*.2, 0), 1.17, .13, .34, .24, (ochre, white, cobalt)[j], turn, bevel=.03)


def ware(x, y, k, turn):
    """What lies on the others' counters: wheels, cable, tool cases and bearings; honey, greens, sample cases and lenses."""
    if hs.STYLE == 'league':
        if k == 0:
            cog((x, y, 1.05), (x, y, 2), .24)
            cog((x, y, 1.15), (x, y, 2), .16)
        elif k == 1:
            for j in range(3):
                lathe(x, y, [(.15, 1.05+j*.09), (.26, 1.07+j*.09), (.26, 1.12+j*.09), (.15, 1.13+j*.09)], dark, 12, False)
        elif k == 2:
            box(x, y, 1.2, .66, .4, .3, dark, turn, bevel=.03)
            for j in sides:
                box(*off(x, y, turn, j*.25, 0), 1.2, .1, .43, .32, orange, turn, bevel=.02)
            box(x, y, 1.38, .3, .05, .05, steel, turn)
        else:
            for j in range(3):
                lathe(*off(x, y, turn, -.24+j*.24, 0), [(.05, 1.05), (.1, 1.06), (.1, 1.22+.06*j), (.05, 1.23+.06*j)], steel, 10, False)
    elif k == 0:
        for j in range(3):
            q = off(x, y, turn, -.22+j*.22, .08*(-1)**j)
            lathe(*q, [(.08, 1.05), (.09, 1.08), (.09, 1.26), (.07, 1.29)], honey, 10)
            lathe(*q, [(.075, 1.29), (.075, 1.33), (0, 1.34)], brass, 8, False)
    elif k == 1:
        box(x, y, 1.13, .62, .44, .18, wood, turn, bevel=.02)
        for j in sides:
            fc.bush(*off(x, y, turn, j*.15, 0), 1.2, .17, 'small', j+2)
    elif k == 2:
        box(x, y, 1.18, .6, .4, .27, enamel2, turn, bevel=.04)
        box(x, y, 1.2, .62, .42, .04, cobalt, turn)
        box(x, y, 1.34, .24, .05, .05, steel, turn)
    else:
        for j in range(2):
            q = off(x, y, turn, -.17+j*.34, 0)
            lathe(*q, [(.12, 1.05), (.04, 1.09), (.04, 1.2)], steel, 10, False)
            lens((*q, 1.36), (*off(*q, turn, 0, 1), 1.36), .16)


def cog(a, b, r):
    """A gearwheel at a, its axle towards b."""
    spun(a, b, [(0, .25*r), (0, .8*r), (.35*r, .8*r), (.35*r, .25*r)], steel, 14)
    a, b = Vector(a), Vector(b)
    v = (b-a).normalized()
    p = v.cross(Vector((0, 0, 1)) if abs(v.z) < .9 else Vector((1, 0, 0))).normalized()
    q = v.cross(p)
    for i in range(9):
        t = math.tau*i/9
        o = a+v*.17*r+(p*math.cos(t)+q*math.sin(t))*.88*r
        bar(tuple(o-v*.15*r), tuple(o+v*.15*r), .13*r, steel, 4)


def lens(a, b, r):
    spun(a, b, [(-.12*r-.02, r), (.12*r+.02, r), (.12*r+.02, .84*r), (-.12*r-.02, .84*r)], cobalt, 16)
    spun(a, b, [(-.1*r, .85*r), (-.02, .5*r), (0, 0)], clear, 14)
    spun(a, b, [(.1*r, .85*r), (.02, .5*r), (0, 0)], clear, 14)


def pendant(x, y, z=3., s=1.):
    """A brass lamp on its cord."""
    with fine():
        bar((x, y, H), (x, y, z+.5*s), .025, dark, 4)
        lathe(x, y, [(.08*s, z+.5*s), (.14*s, z+.42*s), (.46*s, z+.1*s), (.48*s, z)], brass, 14)
        lathe(x, y, [(0, z+.06*s), (.4*s, z+.06*s)], warm, 14, False)


def planter(x, y, w=2.4, d=.8, turn=0, seed=0):
    block(x, y, 0, .62, w, d, enamel2, turn, bevel=.05)
    box(x, y, .63, w-.16, d-.16, .06, fc.soil, turn)
    with fine():
        for i in range(max(2, round(w/.8))):
            n = max(2, round(w/.8))
            fc.bush(*off(x, y, turn, (i-(n-1)/2)*.75, 0), .6, .55, 'small', seed+i)


def planter_up(x, y, z, seed):
    """A trough under the ceiling with green that hangs out of it."""
    box(x, y, z, 2.2, .5, .36, enamel2, bevel=.05)
    for i in range(4):
        fc.bush(x-.8+i*.54, y, z-.12-.16*((i+seed) % 3), .4, 'small', seed+i)


def buoy(x, y, z, turn, r=.36):
    """A life ring on a wall, white and orange; with the League a gearwheel, with the Assembly a lens."""
    with fine():
        if hs.STYLE != 'compact':
            (cog if hs.STYLE == 'league' else lens)((*off(x, y, turn, 0, .1), z), (*off(x, y, turn, 0, 1), z), r)
            return
        pts = [(*off(x, y, turn, r*math.cos(math.tau*i/16), .1), z+r*math.sin(math.tau*i/16)) for i in range(17)]
        for i in range(16):
            bar(pts[i], pts[i+1], .085, orange if i//2 % 4 != 1 else white, 7)


def coil(x, y, z, turn):
    with fine():
        for k in range(3):
            pts = [(*off(x, y, turn, (.2+.03*k)*math.cos(math.tau*i/10), .06+.07*k), z+(.34+.03*k)*math.sin(math.tau*i/10)) for i in range(11)]
            for i in range(10):
                bar(pts[i], pts[i+1], .035, rope, 5)


def bank(x, y, turn, w=3.):
    """A bench with a back, for who waits."""
    box(x, y, .45, w, .56, .14, leather, turn, bevel=.05)
    box(*off(x, y, turn, 0, -.3), .85, w, .12, .7, leather, turn, bevel=.04)
    with fine():
        for k in sides:
            box(*off(x, y, turn, k*(w/2-.2), 0), .2, .1, .5, .4, brass, turn)
    solid(x, y, .3, w, .7, .6, turn)
    solid(*off(x, y, turn, 0, -.3), .6, w, .14, 1.2, turn)


def cafe_table(x, y, seed=0):
    lathe(x, y, [(.32, 0), (.3, .04), (.06, .1), (.06, .7), (.62, .71), (.64, .76), (0, .77)], wood, 18, False)
    solid(x, y, .4, .95, .95, .8)
    with fine():
        for i in range(4):
            t = 45+90*i+seed*7
            px, py = off(x, y, t, 0, 1.02)
            lathe(px, py, [(.18, 0), (.05, .05), (.05, .42), (.21, .43), (.21, .5), (0, .51)], leather, 10, False)
            qx, qy = off(x, y, t, .08, .38)
            if (i+seed) % 3:
                lathe(qx, qy, [(.04, .77), (.045, .87), (0, .87)], white, 8, False)
            else:
                lathe(qx, qy, [(.05, .77), (.13, .79), (.0, .785)], white, 10, False)
        lathe(x, y, [(.05, .77), (.05, .9), (.02, .98), (0, .98)], brass, 8)


def shop_front(gx, y, turn, name, w=18., out=.45):
    """The fascia over a room's way in."""
    x, y = off(-gx, y, turn, 0, 0)
    box(*off(x, y, turn, 0, out/2), 4.35, w, out, .95, cobalt, turn, bevel=.07)
    letters(name, *off(x, y, turn, 0, out+.02), 4.33, 1.02, turn, white)
    with fine():
        for k in sides:
            box(*off(x, y, turn, k*(w/2-.25), out/2), 4.35, .3, out+.1, 1.1, brass, turn, bevel=.03)
        box(*off(x, y, turn, 0, out/2), 3.83, w-1, .2, .07, warm, turn)


def room(gx, cy, front, back=(), east=(), west=(), skin=plaster, inn=plaster, floor=None):
    """One of the six, 20 x 26 m. front, back: the openings towards the cross hall and away from it, `at` along gx as one looks at
    the wall from outside; east, west: in the long walls, `at` along Blender's +Y. Dado and rail outside."""
    x = -gx
    n, s = (back, front) if cy > 0 else (front, back)
    fk.room(x, cy, 20, 26, 0, H, skin, inn, north=n, south=s, east=east, west=[dict(o, at=-o['at']) for o in west], t=.3, frame=steel)
    if floor:
        box(x, cy, .006, 19.4, 25.4, .012, floor)
    with fine():
        for k in sides:
            box(x+k*10.03, cy, .3, .08, 26, .6, under)
            box(x+k*10.03, cy, 4.3, .08, 26, .4, cobalt)
            box(x+k*10.04, cy, 4.05, .1, 26, .06, brass)
        f = math.copysign(1, cy)                        # and at the end towards the gallery
        for a, w in ((0, 20),) if not back else ((-5.2, 9.6), (9.35, 1.3)) if back[0]['w'] < 3 else ():
            box(x+a*f, cy+f*13.03, .42, w, .07, .84, dado())
            box(x+a*f, cy+f*13.05, .87, w, .12, .07, brass)
        box(x, cy+f*13.03, 4.85 if back and back[0]['w'] > 3 else 4.3, 20, .08, .4, cobalt)
        if not (back and back[0]['w'] > 3):
            t = 0 if f > 0 else 180
            for i in (-1, 1):
                chart(x-2.6*f+i*3.4, cy+f*13, 2.3, t, 2.6, 1.7, int(gx)+i)
                globes(x-2.6*f+i*5.6, cy+f*13., 2.7, t, .8)
            cloth(x-2.6*f, cy+f*13, 3.8, t, 1.6, 2.6)


# ---- the six rooms, each round (x, y) of Blender, its way in on the side of the cross hall ------------------------------------

def stores(gx, cy):
    """Chandlers' Row: six counters, three to a side, and what hangs behind them."""
    x = -gx
    for k in sides:
        for i, q in enumerate((-7.2, 0, 7.2)):
            t = -90*k                                   # looks to the middle
            if (i+(k > 0)) % 2:
                ware_counter(x+k*5.6, cy+q, t, 4.8, i+3*(k > 0))
            else:
                fc._counter(x+k*5.6, cy+q, 0, t, i*2+(k > 0), 4.6)
            fc.rack(x+k*8.9, cy+q, 0, t, 5.4, 2.4, 5, i+3*(k > 0))
            pendant(x+k*4.4, cy+q-1.2)
            pendant(x+k*4.4, cy+q+1.2)
            wx = x+k*9.82
            if (i+(k > 0)) % 2:
                buoy(wx, cy+q-1.3, 3.2, t, .42)
                coil(wx, cy+q+.2, 3.2, t)
                coil(wx, cy+q+1.3, 3.2, t)
            else:
                with fine():
                    for j in range(6):
                        box(*off(wx, cy+q, t, -1.6+j*.62, .16), 3.2, .3, .16, .7, (ochre, cobalt, orange, white, ochre, cobalt)[j], t, bevel=.05)
                    bar((*off(wx, cy+q, t, -2, .16), 3.62), (*off(wx, cy+q, t, 2, .16), 3.62), .03, brass, 6)
    f = math.copysign(1, cy)
    trim(x, cy, 19.4, 25.4, (('s' if f > 0 else 'n', 0, 5.4), ('n' if f > 0 else 's', 7.6*f, 2.2)))
    beams(x, cy, 19.4, (-10.4, -3.9, 3.9, 10.4))
    box(x, cy, .012, 5.2, 21, .012, fc.flag)            # a runner down the row
    for k in sides:
        box(x+k*2.7, cy, .014, .16, 21, .014, brass)
    # the back wall: chandlery in drawers, the row's own board
    b = cy+math.copysign(12.6, cy)
    t = 180 if cy > 0 else 0
    for i in (-1, 0, 1):
        fc.lockers(x+i*4.2, b, 0, t, 6, (cobalt, enamel2, cobalt)[i+1])
    box(x, b, 3.4, 12, .12, 1.5, cobalt, bevel=.04)
    letters(dict(compact='ROPE  LAMPS  STORES', league='TOOLS  LINES  BEARINGS', assembly='SEED  LINES  LENSES')[hs.STYLE], *off(x, b, t, 0, .08), 3.36, 1.25, t, white)


def exchange(gx, cy):
    """The Soundings desk: a long counter with three clerks under the public board (the client writes the shuttle's times on it)."""
    x, f = -gx, math.copysign(1, cy)
    t = 180 if f > 0 else 0                              # what looks towards the way in
    y = cy+f*7.4
    block(x, y, 0, 1.12, 13., .9, enamel2, bevel=.08)
    box(x, y, 1.15, 13.3, 1.2, .08, wood, bevel=.03)
    box(*off(x, y, t, 0, .47), .56, 12.6, .06, .5, cobalt)
    for k in sides:
        block(x+k*6.1, y+f*1.9, 0, 1.12, .9, 3., enamel2, bevel=.08)
        box(x+k*6.1, y+f*1.9, 1.15, 1.2, 3.3, .08, wood, bevel=.03)
    for i in (-1, 0, 1):
        desk(x+i*3.9, y+f*2.6, 0, t+180, 2.6)
        with fine():
                lathe(x+i*3.9+1., y, [(.12, 1.19), (.12, 1.22), (.02, 1.24), (.02, 1.5), (.14, 1.52), (.05, 1.62)], brass, 10)
    trim(x, cy, 19.4, 25.4, (('s' if f > 0 else 'n', 0, 5.4),), z=5.3)
    beams(x, cy, 19.4, (-10.4, -3.9, 3.9, 10.4))
    box(x, cy-f*3., .012, 3.4, 19, .012, fc.flag)
    for k in sides:
        box(x+k*1.8, cy-f*3., .014, .12, 19, .014, brass)
        for i, q in enumerate((-3.75, 3.75)):
            cloth(x+k*9.7, cy+q, 4.9, -90*k, 1.5, 3.2)
        chart(x+k*8.2, cy+f*12.62, 2.6, 180 if f > 0 else 0, 2.4, 1.7, 2+k)
    b = cy+f*12.62
    box(x, b, 3.3, 13., .16, 3., steel, bevel=.05)
    box(*off(x, b, t, 0, .1), 3.3, 12.4, .06, 2.5, board, t)
    with fine():
        for k in sides:
            box(*off(x, b, t, k*6.3, .14), 3.3, .1, .1, 2.6, brass, t)
    if hs.STYLE == 'league':                            # a platform scale in the way in, its dial beside it
        box(x, cy-f*8.4, .03, 3.6, 3.6, .05, fc.grate, bevel=.01)
        hs.frame_mark(x, cy-f*8.4, 4., 4., ochre, .2, .02)
        box(x+3.1, cy-f*8.4, .9, .34, .34, 1.8, under, bevel=.05)
        for k in sides:
            spun((x+3.1, cy-f*8.4, 2.2), (x+3.1, cy-f*8.4+k, 2.2), [(.0, .56), (.16, .56), (.18, .5), (.16, .47)], brass, 20)
            spun((x+3.1, cy-f*8.4, 2.2), (x+3.1, cy-f*8.4+k, 2.2), [(.14, .48), (.15, 0)], white, 20)
            with fine():
                box(x+3.1, cy-f*8.4+k*.17, 2.32, .04, .03, .36, hs.hold, 0, 0, 25)
        solid(x+3.1, cy-f*8.4, 1.3, .6, .5, 2.6)
    elif hs.STYLE == 'assembly':                        # the home world, on a stand
        gx_, gy = x+3.4, cy-f*8.6
        lathe(gx_, gy, [(.62, 0), (.6, .3), (.2, .5), (.16, .9)], enamel, 16)
        lathe(gx_, gy, [(.8*math.sin(math.pi*i/10), 1.7-.8*math.cos(math.pi*i/10)) for i in range(11)], fc.sea, 20)
        with fine():
            for i in range(9):
                t, w = 2.4*i, -.5+.13*i
                k = math.sqrt(max(.05, .78**2-w*w))
                fc.bush(gx_+k*math.cos(t), gy+k*math.sin(t), 1.7+w-.12, .2, 'small', i)
        spun((gx_, gy, 1.7), (gx_+.3, gy, 2.7), [(-.05, 1.05), (.05, 1.05), (.05, .95), (-.05, .95)], brass, 24)
        solid(gx_, gy, 1.2, 1.3, 1.3, 2.4)
    for i in range(3):                                  # rows for who waits
        for k in sides:
            bank(x+k*4.4, cy+f*(2.2-i*3.1), t+180, 4.4)
    for k in sides:
        planter(x+k*8.8, cy-f*9.6, 1., 3., 0, 3+k)
        fc.table(x+k*8.4, cy+f*9.8, 0, 1.4, 2.6, 0, False)
        with fine():
            box(x+k*8.4, cy+f*9.8, .8, 1.1, 1.6, .02, white, 8*k)
            box(x+k*8.4, cy+f*9.4, .82, .7, .6, .02, fc.sea, 20*k)
        for q in (-6, 1, 8):
            globes(x+k*9.85, cy+q, 2.7, -90*k, .9)


def hoist(x, y):
    """The League mends a crane's winch: its drum with the wire on it, its gears, its motor, under a chain block."""
    for k in sides:
        block(x, y+k*2.2, .7, 1.05, 2.6, .3, under, bevel=.05, hard=False)
        fk.shape([(x+a, y+k*2.2+e*.16, z) for e in sides for a, z in ((-1.1, 1.05), (1.1, 1.05), (.5, 2.3), (-.5, 2.3))],
                 [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], cobalt, .04)
    spun((x, y-2., 1.8), (x, y+2., 1.8), [(0, .2), (0, 1.05), (.14, 1.05), (.14, .74), (3.86, .74), (3.86, 1.05), (4., 1.05), (4., .2)], under, 22)
    with fine():
        for i in range(17):                             # the wire
            spun((x, y-1.75+i*.21, 1.8), (x, y+3, 1.8), [(0, .74), (.02, .8), (.09, .82), (.17, .8), (.19, .74)], hs.copper if i < 11 else steel, 18)
    cog((x, y+2.4, 1.8), (x, y+4, 1.8), 1.05)
    cog((x-1.05, y+2.45, 1.15), (x-1.05, y+4, 1.15), .42)
    box(x, y-3.1, 1.35, 1.5, 1.4, 1.3, ochre, bevel=.12)
    spun((x, y-3.9, 1.5), (x, y-3.1, 1.5), [(0, 0), (0, .5), (.1, .58), (.8, .58)], steel, 16)
    beam_ = (x, y-4.6, 5.5), (x, y+4.6, 5.5)
    hs.beam(*beam_, .5, .36, ochre)
    box(x, y+.4, 5.05, .7, .9, .5, under, bevel=.06)
    with fine():
        for k in sides:
            bar((x+k*.12, y+.4, 4.8), (x+k*.12, y+.4, 3.5), .03, steel, 4)
            bar((x, y+.4, 3.3), (x, y+.4+k*1.2, 2.66), .035, orange, 4)
    box(x, y+.4, 3.4, .3, .3, .34, ochre, bevel=.05)


def telescope(x, y):
    """The Assembly grinds a survey telescope: the tube on its cradle, the great lens before it, a ring of light over it."""
    for k in sides:
        fk.shape([(x+a, y+k*2.2+e*.18, z) for e in sides for a, z in ((-1.2, .7), (1.2, .7), (.95, 1.5), (.5, 1.2), (-.5, 1.2), (-.95, 1.5))],
                 [tuple(range(6)), tuple(range(6, 12))]+[(j, (j+1) % 6, (j+1) % 6+6, j+6) for j in range(6)], cobalt, .04)
    spun((x, y-2.9, 1.95), (x, y+2.6, 1.95), [(0, .3), (0, .55), (.3, .62), (1.6, .66), (1.8, .8), (5.1, .86), (5.2, .95), (5.5, .95), (5.5, .82), (5.1, .8)], enamel, 24)
    for a, q in ((1.75, .84), (3.6, .9)):
        spun((x, y-2.9+a, 1.95), (x, y+2.6, 1.95), [(0, q-.04), (0, q+.05), (.3, q+.05), (.3, q-.04)], cobalt, 24)
    lens((x, y+2.5, 1.95), (x, y+4, 1.95), .82)
    lens((x, y+3.5, 1.95), (x, y+5, 1.95), .95)
    block(x, y+3.5, .55, .98, 1.2, .3, under, hard=False)
    spun((x, y-3.6, 1.95), (x, y-2.9, 1.95), [(0, 0), (0, .2), (.4, .24), (.4, .3), (.7, .3)], brass, 16)
    lathe(x, y, [(1.5, 4.6), (1.75, 4.6), (1.75, 4.8), (1.5, 4.8), (1.5, 4.6)], enamel, 28)
    lathe(x, y, [(1.52, 4.59), (1.73, 4.59)], warm, 28, False)
    with fine():
        for i in range(3):
            t = math.tau*i/3
            bar((x+1.62*math.cos(t), y+1.62*math.sin(t), 4.8), (x+1.62*math.cos(t), y+1.62*math.sin(t), H), .025, steel, 4)


def workshop(gx, cy):
    """The rescue shop: a lifeboat on its cradle, benches, slings to mend, a wall of tools."""
    x, f = -gx, math.copysign(1, cy)
    dict(compact=lambda a, b: fc.lifeboat(a, b, .55, 0, 0, .74), league=hoist, assembly=telescope)[hs.STYLE](x-2.4, cy+f*2.6)
    for q in (-2.2, 2.2):
        block(x-2.4, cy+f*2.6+q, 0, .7, 2.8, .5, ochre, bevel=.08)
    solid(x-2.4, cy+f*2.6, 1.6, 3., 8., 2.2)
    hs.frame_mark(x-2.4, cy+f*2.6, 5.4, 10.4, ochre, .14)
    for i, q in enumerate((-8, -2.6, 2.8, 8.2)):        # benches along the wall at +x
        bx = x+8.7
        box(bx, cy+q, .86, 1.3, 4., .1, wood, bevel=.02)
        box(bx, cy+q, .42, 1.1, 3.7, .76, cobalt if i % 2 else under, bevel=.04)
        solid(bx, cy+q, .46, 1.3, 4., .92)
        with fine():
            for j in range(3):
                box(bx-.57, cy+q-1.2+j*1.2, .6, .03, 1.05, .3, enamel2)
                box(bx-.2+.2*j, cy+q-1.1+j, 1., .3, .42, .18, (orange, steel, ochre)[(i+j) % 3], 15*j, bevel=.03)
        box(x+9.78, cy+q, 2.2, .1, 4., 1.7, enamel2)
        with fine():
            for j in range(9):
                box(x+9.68, cy+q-1.7+j*.42, 2.2+.12*(j % 3), .06, .09, .5+.14*((j*5+i) % 4), (steel, brass, orange)[(j+i) % 3])
        pendant(bx-.4, cy+q, 2.9)
    trim(x, cy, 19.4, 25.4, (('s' if f > 0 else 'n', 0, 5.4), ('n' if f > 0 else 's', 7.6*f, 2.2)), under, .85, ochre)
    beams(x, cy, 19.4, (-10.4, -3.9, 3.9, 10.4), steel)
    # life vests on a rail at the wall, by the way in
    px = x-9.1
    bar((px, cy-f*4.9, 2.), (px, cy-f*9.7, 2.), .04, steel, 6)
    with fine():
        for i in range(9):
            q = cy-f*(5.2+i*.52)
            box(px, q, 1.5, .5, .2, .62, (cobalt if hs.STYLE == 'assembly' else orange) if i % 4 else ochre, bevel=.08)
            box(px, q, 1.44, .52, .22, .1, white)
            bar((px, q, 1.8), (px, q, 2.02), .015, steel, 4)
    solid(px, cy-f*7.3, 1.1, .6, 5., 2.2)
    fc.genset(x-8.2, cy-f*.4, 0, 90, 3.)
    fc.lockers(x-9.6, cy+f*8.6, 0, 90, 8, orange)
    for i in range(4):
        buoy(x-9.66, cy-f*(9.4-i*1.3), 3.1, 90, .42)
    fc.rack(x-1.5, cy+f*12.2, 0, 180 if f > 0 else 0, 6, 2.4, 6, 4)
    fc.rack(x+5.2, cy+f*12.2, 0, 180 if f > 0 else 0, 5, 2.4, 5, 1)


def bunks(gx, cy, watch=False):
    """Four berths behind walls of their own and curtains, a table between them. Nobody has to pass through."""
    x, f = -gx, math.copysign(1, cy)
    for k in sides:
        for j, q in enumerate((-7.6, 1.2)):
            c = cy-f*1.6-q*f                              # the middle of a berth, 6.4 x 7.4 m
            bx = x+k*6.5
            for e in sides:
                wall((bx+k*3.2, c+e*3.6) if k*e > 0 else (bx-k*3.2, c+e*3.6), (bx-k*3.2, c+e*3.6) if k*e > 0 else (bx+k*3.2, c+e*3.6), 0, 2.7, planks, planks, t=.16)
            wall((bx-k*3.2, c-3.6*k), (bx-k*3.2, c+3.6*k), 0, 2.7, lining, planks, openings=[door(1.6*(1 if k > 0 else -1)*f, 1.7, 2.3)], t=.16, frame=brass)
            fc.cot(bx+k*2.1, c+f*1.6, 0, 0 if f > 0 else 180)
            box(bx+k*3., c, 1.5, .12, 6.6, .1, brass)
            fc.lockers(bx+k*2.75, c-f*2.2, 0, -90*k, 3, cobalt if j else enamel2)
            desk(bx-k*.6, c+f*3.1, 0, 0 if f > 0 else 180, 1.3)
            fc.bench(bx-k*.6, c+f*2., 0, 0, 1.2)
            box(bx, c, .01, 3.4, 4.4, .02, fc.flag)
            globes(bx+k*2., c+f*3.5, 1.9, 180 if f > 0 else 0, .6)
            with fine():
                for i in range(4):                      # the curtain, half drawn
                    box(bx-k*3.32, c+f*(1.6+.2+.2*i), 1.2, .08, .18, 2.2, fc.flag)
                box(bx+k*.8, c-f*3.45, 1.7, 1., .06, .7, fc.sea)
    fc.table(x, cy+f*5, 0, 1.5, 3.4, 0)
    fc.table(x, cy-f*4.6, 0, 1.5, 3.4, 0) if watch else planter(x, cy-f*4.6, 1., 3., 0, 4)
    trim(x, cy, 19.4, 25.4, (('s' if f > 0 else 'n', 0, 2.6),), z=5.2)
    beams(x, cy, 19.4, (-10.4, -3.9, 3.9, 10.4))
    box(x, cy, .02, 3.6, 22, .014, fc.flag)
    b, t = cy+f*12.62, 180 if f > 0 else 0
    cloth(x, b, 4.9, t, 2.4, 2.4)
    fc.lockers(x, b, 0, t, 8, cobalt)
    for q in (-6, 0, 6):
        pendant(x, cy+q, 2.7, .9)


def cafe(gx, cy):
    """The Lantern café: a counter at the way in, nine tables, and glass from wall to wall towards the freighter's berth."""
    x, f = -gx, math.copysign(1, cy)                    # f < 0: the glass is at -Y
    y = cy-f*6.
    trim(x, cy, 19.4, 25.4, (('s' if f > 0 else 'n', 0, 5.4),), h=.76, z=4.75)
    beams(x, cy, 19.4, (-11.6, -8.7, -5.8, -2.9, 0, 2.9, 5.8, 8.7, 11.6), wood, 5.2, .3)
    for k in sides:
        box(x+k*4.8, cy, 5.32, .3, 25.2, .24, wood)
        for q in (-6, 6):
            for i in sides:
                bar((x+k*4.8, cy+q+i*3, 5.4), (x+k*4.8, cy+q+i*3, H), .03, steel, 4)
    cx = x+7.6
    block(cx-1.6, y, 0, 1.1, .8, 8.4, enamel2, bevel=.07)
    box(cx-1.6, y, 1.14, 1.1, 8.7, .09, wood, bevel=.03)
    box(cx-2.02, y, .6, .05, 8., .5, cobalt)
    block(x+9.45, y, 0, 1., .7, 8.4, steel, bevel=.05)
    with fine():
        for i in range(5):                          # urns, pans, bread
            lathe(x+9.45, y-3.4+i*1.6, [(.24, 1.), (.26, 1.1), (.26, 1.55), (.12, 1.68), (.04, 1.75)], brass if i % 2 else steel, 12)
        for z in (2.1, 2.6):
            box(x+9.6, y, z, .4, 8., .06, wood)
            for i in range(16):
                lathe(x+9.6, y-3.7+i*.5, [(.07, z+.03), (.08, z+.2+.05*(i % 3)), (0, z+.21+.05*(i % 3))], (white, brass, orange, cobalt)[(i*3) % 4], 7, False)
        for i in range(4):
            a = y-3.2+i*2.1
            lathe(cx-2.5, a, [(.2, 0), (.05, .05), (.05, .7), (.2, .71), (.2, .78), (0, .79)], leather, 10, False)
    for i in range(4):
        pendant(cx-1.7, y-3.2+i*2.1, 2.6)
    for i, (a, b) in enumerate(((-6.6, 8.6), (-6.6, 4.), (-6.6, -.6), (-1.8, 6.6), (-1.8, 2.), (-6.6, -5.4), (3., 8.6), (7.2, 7.), (3., 4.))):
        cafe_table(x+a, cy+f*b, i)
        if i % 2 == 0:
            pendant(x+a, cy+f*b, 2.5, .9)
    for k in sides:
        planter(x+k*8.4, cy+f*12.2, 2.6, .8, 0, 5+k)
        if hs.STYLE == 'assembly':                      # the orchard
            tree(x+k*8.4, cy+f*12.2, .6, 4.2, 3+k)
    for q in (-8, -3.2, 1.6):
        globes(x-9.85, cy+q*f, 2.6, 90, .9)
    box(x-9.8, cy-f*9., 2.2, .08, 2.6, 1.6, board)


# ---- the whole --------------------------------------------------------------------------------------------------------------

ROOMS = dict(tidemark=('CHANDLERS\' ROW', 'SOUNDINGS DESK', 'RESCUE SHOP', 'PILOT BUNKS', 'LANTERN CAFE', 'NIGHT WATCH'),
             cinderbank=('TOOL ARCADE', 'WEIGH OFFICE', 'HOIST REPAIR', 'RIGGERS\' REST', 'SHIFT KITCHEN', 'DRIVERS\' REST'),
             ilex=('FIELD SUPPLIES', 'SURVEY DESK', 'OPTICS LAB', 'SURVEY CABINS', 'ORCHARD CAFE', 'CREW CABINS'))


@piece('Public hall of Tidemark Station, 76 x 70 m: six rooms round a cross hall, a gallery with windows round them, a shut storey above')
def tidemark_annex():
    annex('tidemark')


@piece('Public hall of Cinderbank Station: as Tidemark\'s, its bridge on the other side, with the League\'s trestles and trades')
def cinderbank_annex():
    annex('cinderbank')


@piece('Public hall of Ilex Station: as Tidemark\'s, with the Assembly\'s round arches, a garden dome and an optics lab')
def ilex_annex():
    annex('ilex')


def annex(home):
    hs.site(home)
    big = [window(a, 6.2, 3.3, .95, pane=clear, bars=3) for a in (-31.5, -22.5, -13.5, -4.5, 4.5, 13.5, 22.5, 31.5)]
    flank = [window(a, 5.4, 3., 1.05, pane=clear, bars=2) for a in (-28.2, -18.8, -9.4, 9.4, 18.8, 28.2)]
    links = [bay(a, 6., 4.2) for a in (-12, 12)]+[window(a, 5., 3., 1.05, pane=clear, bars=2) for a in (-29.5, 29.5)]
    way = [bay(0, 5., 3.6)]                             # to the bridge, on the pier's side
    shell(links, big, flank+way if hs.O > 0 else flank, flank if hs.O > 0 else flank+way)
    side(0, -D/2, 180, 72, 8, 'w'*8)
    for k in sides:
        side(k*W/2, 0, 90*k % 360, 65.8, 7, 'wwwowww' if k == hs.O else 'wwwbwww')
    for s in sides:                                     # towards the hangar only what the block over the links leaves free
        side(s*29.2, D/2, 0, 13.6, 1, 'w')
    roof_and_keel()
    with fine():
        inside(*zip(ROOMS[home], (stores, exchange, workshop, bunks, cafe, lambda g, c: bunks(g, c, True))), hs.O)


def inside(r1, r2, r3, r4, r5, r6, bridge):
    """The six rooms by the plan's numbers, the cross hall, the ways between them and the gallery round it all."""
    shop = [bay(0, 5., 3.5), window(-6.2, 5.6, 2.3, .95, pane=clear, bars=2), window(6.2, 5.6, 2.3, .95, pane=clear, bars=2)]
    look = [window(a, 4.6, 2.2, 1.05, pane=clear, bars=2) for a in (-7.5, 0, 7.5)]
    quiet = [door(0, 2.2, 2.6)]+[window(a, 4., 1., 3.2, pane=clear, bars=2) for a in (-6, 6)]
    glass = [window(0, 18.4, 3.4, .8, pane=clear, bars=6)]
    for (name, fill), gx in zip((r1, r2, r3), (-24, 0, 24)):
        room(gx, 18, shop, back=[door(-7.6, 1.8, 2.6)] if gx else (), east=look if gx == 0 else (), west=look if gx == 0 else (),
             floor=planks if gx < 0 else None)
        shop_front(gx, 5, 180, name)
        fill(gx, 18)
    for (name, fill), gx in zip((r4, r5, r6), (-24, 0, 24)):
        room(gx, -18, shop if gx == 0 else quiet, east=(), west=() if gx else look,
             back=glass if gx == 0 else (), floor=planks)
        shop_front(gx, -5, 0, name, 18 if gx == 0 else 9)
        fill(gx, -18)
    # the cross hall
    box(0, 0, .008, 70, .24, .014, brass)
    for k in sides:
        box(0, k*1.9, .007, 66, .1, .012, cobalt)
        hs.frame_mark(k*12, 0, 3.6, 9.4, cobalt, .16)
    for x in (-34.6, -14.6, -9.4, 9.4, 14.6, 34.6):
        arch(x, 0, 90, 4.1, 4.9, deep=.6)
    for s in sides:                                     # where a corridor meets the gallery, and the links
        for y in (31.4, 5.4, -5.4, -31.4):
            arch(s*12, y, 0, 1.75, 3.6, deep=.5, thick=.3, lamp=abs(y) > 31)
    for gx in (-24, 0, 24):                             # boards along the hall, and what hangs between the ways in
        for q in sides:
            for k in sides:
                box(gx+k*6.2 if (q > 0 or gx == 0) else gx+k*5.7, q*4.97, .42, 7.2 if (q > 0 or gx == 0) else 8.4, .07, .84, dado())
    for q in sides:
        for gx in (-24, 24):
            if q < 0:
                for k in sides:
                    cloth(gx+k*3.1, q*5, 3.05, 0, 1.3, 2.1)
                    chart(gx+k*8.4, q*5, 2.1, 0, 1.9, 1.3, 3+k)
    strips((-28, -20, -12, -4, 4, 12, 20, 28), (0,), 0, 3.2)
    strips((-12, 12), (28, 22, 16, 10, -10, -16, -22, -28), 90, 2.2)
    for gx in (-24, 0, 24):
        for cy in (18, -18):
            strips((gx-5, gx+5), (cy-8, cy, cy+8), 0, 2.6)
    strips((-30, -20, -6, 6, 20, 30), (33, -33), 0, 2.4)
    for s in sides:
        strips((s*35.8,), (-26, -14, 14, 26), 90, 2.4)
    for i, x in enumerate((-22, -4, 4, 22)):            # seats and green in the hall
        planter(x+(3.2 if i % 2 else -3.2), 0, 1.6, .9, 0, i)
        bank(x, .02, 0 if i % 2 else 180, 3.4)
    if hs.STYLE == 'league':                            # girders along the hall
        for k in sides:
            lattice((-36.4, k*3.7, 5.95), (36.4, k*3.7, 5.95), .72, 36)
    elif hs.STYLE == 'assembly':                        # light in the coves, and green that hangs from them
        for k in sides:
            for a, b in ((-34, -15.2), (-9, 9), (15.2, 34)):
                box((a+b)/2, k*4.5, 5.9, b-a, 1.1, .08, hs.vaulted, 0, k*40)
        for i, a in enumerate((-29, -19, -5, 5, 19, 29)):
            for k in sides:
                planter_up(a, k*4.6, 5.0, i+k)
    # the far end of the hall: the station's name over a picture of the harbour
    x, t = -bridge*(W/2-.75), 90*bridge
    box(x, 0, 2.7, 9.4, .1, 3.8, cobalt, t, bevel=.04)
    hs.emblem(*off(x, 0, t, 0, .06), 3.1, 1.25, t)
    with fine():
        for i in range(9):                              # the swell under it
            box(*off(x, 0, t, -4+i, .08), 1.25+.12*(-1)**i, .9, .04, .22, fc.sea if i % 2 else white, t, 0, 9*(-1)**i)
        box(*off(x, 0, t, 0, .07), 4.75, 9.6, .16, .1, brass, t)
        box(*off(x, 0, t, 0, .07), .75, 9.6, .16, .1, brass, t)
        for k in sides:
            globes(*off(x, 0, t, k*4.95, .05), 3., t, 1.)
    # the gallery: benches at the windows, lockers and pipes between them
    for a in (-27, -18, 0, 18, 27):
        bank(a, -33.3, 180, 3.)
    for s in sides:
        for q in (-28.2, -18.8, 18.8, 28.2):
            bank(s*36.4, q, 90*s, 2.8)
            chart(s*34.05, q, 2.3, 90*s, 2.6, 1.7, int(q))
        for q in (-23.5, 23.5):
            planter(s*36.6, q, 1.8, .7, 90, int(q))
        for q in (-14, 14):
            fc.lockers(s*36.9, q, 0, -90*s, 4, cobalt)
        with fine():
            for z, r in ((5.6, .16), (5.95, .1)):
                pipe([(s*37., -33, z), (s*37., 33, z)], r, white_pipe if r > .12 else brass, 8)
    # the way to the pier
    e = bridge*(W/2-1.2)
    arch(e, 0, 90, 2.5, 3.6, ochre, .5, .5)
    box(e-bridge*.3, 0, 4.75, .16, 5.6, .8, cobalt, bevel=.03)
    letters(hs.YARD, e-bridge*.4, 0, 4.72, .62, 90 if bridge < 0 else 270, white)
    for k in sides:
        block(e-bridge*2.2, k*3.6, 0, 1.1, .9, 1.2, enamel2, bevel=.08)
        with fine():
            box(e-bridge*2.2, k*3.6, 1.25, .5, .6, .08, dark, 90, 20)
    for s in sides:                                     # signs over the two links, for who comes in
        box(s*12, 34.05, 4.85, 7., .14, .8, cobalt, bevel=.03)
        letters('SHUTTLES', s*12, 33.95, 4.82, .6, 180, white)


@piece('The two links between the hangar of Tidemark Station and its public hall, with the hangar\'s rear wall round them')
def tidemark_links():
    links('tidemark')


@piece('The two links between the hangar of Cinderbank Station and its public hall')
def cinderbank_links():
    links('cinderbank')


@piece('The two links between the hangar of Ilex Station and its public hall')
def ilex_links():
    links('ilex')


def links(home):
    """Origin at (0, 0, -34): the hangar's rear wall is at +10, the hall's at -10; the hull is 8 m thick there."""
    hs.site(home)
    for s in sides:
        x = s*12
        box(x, 0, -.35, 6.8, 20, .7, tile)
        solid(x, 0, -2.3, 7.4, 20, 1.6)
        box(x, 0, .006, .2, 20, .012, brass)
        for k in sides:
            panes = [window(-5.6*(1 if k > 0 else -1), 4., 2., 1.1, pane=clear, bars=2)] if k*s > 0 else []
            a, b = (x+k*3.2, -10), (x+k*3.2, 10)
            wall(a if k > 0 else b, b if k > 0 else a, 0, 4.2, enamel, lining, openings=panes, t=.4, frame=steel)
            with fine():
                box(x+k*2.97, 0, .3, .06, 20, .6, under)
                box(x+k*2.97, 0, 1.0, .08, 20, .1, brass)
        slab(x-3.4, -10, x+3.4, 10, 4.6, under, .4, lining, enamel)
        for y in (-9.2, -2.2, 3.4):
            arch(x, y, 0, 2.68, 3.55, deep=.5, thick=.32, hard=False, lamp=y == 3.4)
        with fine():
            for y in (-6, 0, 6.6):
                box(x, y, 4.12, .5, 3., .14, steel)
                box(x, y, 4.03, .34, 2.8, .05, warm)
        # towards the hangar: the arch in its rear wall, its name over it
        _portal(x, 10.1, 3., 4.2, 4.5, 5.7, cobalt)
        box(x, 10.36, 5.1, 6., .1, .72, steel, bevel=.02)
        letters('STATION HALL', x, 10.42, 5.08, .58, 0, white)
        for k in sides:
            globes(x+k*3.75, 10.36, 3., 0, 1.)
        # the wall beside and over it, 6 to 22 m out
        for a, w in ((7.6, 3.2), (19.1, 5.8)):
            box(s*a, 9.98, 3.3, w, .24, 6.2, enamel, bevel=.06)
            box(s*a, 10.06, .5, w+.1, .2, 1., steel)
            box(s*a, 10.12, 1.25, w, .1, .16, brass)
        box(s*19.1, 10.12, 3.8, 5., .1, 3.6, cobalt, bevel=.03)
        hs.emblem(s*19.1, 10.2, 3.9, 1.3, 0)
        box(s*14, 9.98, 6.8, 16, .3, .5, cobalt)
        for a in (8, 12, 16, 20):
            box(s*a, 9.96, 10.4, 3.7, .16, 6.4, enamel2, bevel=.06)
            box(s*a, 10.06, 10.6, 3., .08, 2.4, glass_dark)
            with fine():
                for k in (-1, 0, 1):
                    box(s*a+k, 10.1, 10.6, .08, .06, 2.5, steel)
                box(s*a, 10.1, 11.95, 3.1, .1, .14, warm)
        for a in (6.2, 14, 21.9):
            box(s*a, 10.08, 10.3, .4, .3, 7., steel, bevel=.05)
    # the block that ties the hall to the hull, over both links
    box(0, -4., 10.1, 40, 12.2, 7.8, recess)
    solid(0, -4., 9.6, 40, 12., 9.6)
    for k in sides:
        for y in (-7.4, -1.2):
            plating(k*20, y, 11.6, 5.2, 4.4, 90*k, enamel if y > -4 else enamel2)
            box(k*20.08, y, 8.2, .3, 5.4, 1.4, cobalt, bevel=.06)
    box(0, -4, 14.3, 40.8, 12.2, 1.1, enamel, bevel=.3)
    box(0, -4, 15.3, 16, 9, 1.2, under, bevel=.2)
    truss((-19, -4, -4.6), (19, -4, -4.6), 4., 5., 9, steel, .22)
    solid(0, -4, -4.6, 40, 5.4, 4.4)
    for s in sides:
        pipe([(s*4.5, -10, 5.4), (s*4.5, 2.5, 5.4)], .5, white_pipe, 12)
    # between the links: a tank wall one sees from their windows
    for y in (-7.5, -4, -.5):
        tank((-7.4, y, 1.8), (7.4, y, 1.8), 1.5, enamel2)


def _portal(x, y, half, high, half2, high2, color):
    a, b = hs.rounded(x-half, x+half, 0, high, .5), hs.rounded(x-half2, x+half2, 0, high2, 1.6)
    n = len(a)
    pts = [(u, y+k*.25, z) for k in sides for ring in (a, b) for u, z in ring]
    faces = []
    for i in range(n-1):
        faces += [(i, i+1, n+i+1, n+i), (2*n+i, 2*n+i+1, 3*n+i+1, 3*n+i), (i, i+1, 2*n+i+1, 2*n+i), (n+i, n+i+1, 3*n+i+1, 3*n+i)]
    fk.shape(pts, faces, color, .03)


@piece('Staff bridge of Tidemark Station, 54 m: a shut walk with windows from the public hall to the pier')
def tidemark_bridge():
    staff_bridge(54.)


@piece('Staff bridge of Cinderbank Station, 70 m: it clears the ore arms of the hull')
def cinderbank_bridge():
    hs.site('cinderbank')
    staff_bridge(70.)


@piece('Staff bridge of Ilex Station, 54 m')
def ilex_bridge():
    hs.site('ilex')
    staff_bridge(54.)


def staff_bridge(long):
    """Along X, its origin on the floor in its middle; 6 m wide inside, 3.6 m high."""
    x = long/2
    box(0, 0, -.35, long, 6.8, .7, tile)
    solid(0, 0, -2.3, long, 7.4, 1.6)
    n = round(long/6)
    p = long/n
    for k in sides:
        panes = [window(-x+(i+.5)*p, 3.6, 1.9, 1., pane=clear, bars=2) for i in range(n)]
        a, b = (-x, k*3.2), (x, k*3.2)
        wall(b if k > 0 else a, a if k > 0 else b, 0, 3.6, enamel, lining, openings=panes, t=.4, frame=steel)
        with fine():
            box(0, k*2.97, .3, long, .06, .6, under)
            box(0, k*2.93, 1., long, .07, .08, brass)
            box(0, k*2.6, .007, long, .12, .012, ochre)
        solid(0, k*3.2, -1.2, long, .4, 1.)
    slab(-x, -3.4, x, 3.4, 4., under, .4, lining, enamel)
    extrude((-x, 0, 4.), (x, 0, 4.), [(-3.6, 0), (3.6, 0), (2.4, 1.3), (-2.4, 1.3)], enamel)
    solid(0, 0, 4.6, long, 6.2, 1.2)
    extrude((-x, 0, -.7), (x, 0, -.7), [(-3.6, 0), (3.6, 0), (2.6, -1.3), (-2.6, -1.3)], under)
    for i in range(n+1):
        a = max(-x+.4, min(x-.4, -x+i*p))
        for s, h in ((1, 0), ):
            pts = [(a+e*.4, u, z) for e in sides for u, z in ((-3.95, -1.1), (-2.8, -2.4), (2.8, -2.4), (3.95, -1.1), (3.95, 4.2), (2.6, 5.7), (-2.6, 5.7), (-3.95, 4.2))]
            inner = [(a+e*.4, u, z) for e in sides for u, z in ((-3.4, -.7), (-2.6, -2.), (2.6, -2.), (3.4, -.7), (3.4, 4.), (2.4, 5.3), (-2.4, 5.3), (-3.4, 4.))]
            al = pts+inner
            f = []
            for e in (0, 8):
                f += [(e+j, e+(j+1) % 8, 16+e+(j+1) % 8, 16+e+j) for j in range(8)]
            f += [(j, (j+1) % 8, 8+(j+1) % 8, 8+j) for j in range(8)]
            fk.shape(al, f, cobalt if i % 2 else enamel2)
    with fine():
        for i in range(n):
            a = -x+(i+.5)*p
            box(a, 0, 3.53, 2.6, .5, .14, steel)
            box(a, 0, 3.44, 2.4, .34, .05, warm)
            if i % 3 == 1:
                fc.bench(a, 2.6, 0, 180, 2.)
    truss((-x, 0, -4.4), (x, 0, -4.4), 3.6, 4.6, n, steel, .24)
    solid(0, 0, -4.4, long, 5., 4.)
    for k in sides:
        pipe([(-x, k*1.2, 5.75), (x, k*1.2, 5.75)], .4, white_pipe, 12)


@piece('Gate of the staff bridge, shut: two glazed leaves, 5 x 3.6 m')
def crewgate():
    crew_gate()


@piece('Gate of the staff bridge of Cinderbank Station, shut')
def cinderbank_crewgate():
    hs.site('cinderbank')
    crew_gate()


@piece('Gate of the staff bridge of Ilex Station, shut')
def ilex_crewgate():
    hs.site('ilex')
    crew_gate()


def crew_gate():
    for k in sides:
        box(k*1.25, 0, .5, 2.44, .14, 1., cobalt, bevel=.04)
        box(k*1.25, 0, 3.45, 2.44, .14, .3, cobalt, bevel=.04)
        for i in sides:
            box(k*1.25+i*1.15, 0, 1.8, .14, .14, 3.6, cobalt, bevel=.03)
        box(k*1.25, 0, 2.15, 2.2, .03, 2.3, clear)
        with fine():
            box(k*1.25, 0, 1.95, 2.2, .1, .08, steel)
            for f in sides:
                box(k*1.25, f*.08, .55, 1.9, .04, .14, ochre)
                box(k*.34, f*.12, 1.35, .06, .06, .5, brass)
    for f in sides:
        box(0, f*.1, 2.75, 1.9, .05, .42, dark)
        letters('CREW ONLY', 0, f*.13, 2.74, .36, 0 if f > 0 else 180, amber)
    solid(0, 0, 1.8, 5., .3, 3.6)


def main():
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for key in want or PIECES:
        f, text = PIECES[key]
        hs.site('tidemark')                             # unless the piece says whose it is
        f()
        fk.export(key, text, 7400 if key.endswith('_annex') else None)
    fk.done()


if __name__ == '__main__':
    main()
