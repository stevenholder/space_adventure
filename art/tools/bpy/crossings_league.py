"""The landmarks of the crossings between the League and the Assembly (docs/FRONTIER.md): Chalk Pass, Spindle and
Dust Bowl; struct.common.<piece> too.
Blender 4.5 -b --python art/tools/bpy/crossings_league.py -- [piece ...]
"""
import math
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from crossings import *          # noqa: F403  the field kit, its helpers and carrier, crag, ring
import crossings
import frontier_common as common

fk.SOURCE = 'crossings_league.py'
PIECES = {}


def piece(text, name=None, **more):
    def put(f):
        PIECES[name or f.__name__.rstrip('_')] = (f, text, more)
        return f
    return put


chalk = paint('Sawn chalk', 'bcb6a7', .97)
chalk2 = paint('Sawn chalk, weathered', 'a39c8c', .97)
chalk3 = paint('Chalk with rust in it', '95876d', .97)
raw = paint('Broken chalk', 'c4bdac', .97)
raw1 = paint('Broken chalk, in the light', 'cec8b9', .97)
raw2 = paint('Broken chalk, in the cracks', 'a79e8b', .97)
raw3 = paint('Broken chalk, rust run over it', 'b39c78', .97)
redrock = paint('Red sandstone', 'a4563a', tex='rock', span=9, bump=2.2)
redrock2 = paint('Red sandstone, dark', '7c3d2c', tex='rock', span=7, bump=2.2)
gorge = paint('Gorge rock', 'a45f45', tex='rock', span=8, bump=2.2)
gorge2 = paint('Gorge rock, dark band', '8a4c3a', tex='rock', span=7, bump=2.2)
gorge3 = paint('Gorge rock, pale band', 'b17350', tex='rock', span=9, bump=2.)
sandcap = paint('Pale caprock', 'c08a5c', tex='rock', span=9, bump=2.)
tin = paint('Cream tin', 'd9cda6', tex='ribs', metal=.1)
tinroof = paint('Tin roof', '8f9a96', tex='ribs', metal=.4)
rustroof = paint('Rusted tin roof', '8c4f33', tex='ribs', metal=.3)
gallery_c = paint('Gallery steel', '8a4b2c', tex='steel', metal=.4)
hullc = paint('Tanker shell', 'b9a888', tex='plate', metal=.3)
adobe = paint('Mud plaster', 'b3805a', tex='concrete', span=5)


def flights(x, y0, y1, z0, z1, n, wide=3.6, up=0, hand=ochre, w=1.5, land=tread, floor=True):
    """A stair of n flights that turns between y0 and y1, its two lanes side by side about x; the first goes up
    towards +Y (up=0) or -Y (180), on the left lane as one climbs. A landing at each turn; the last has its own at z1."""
    rise = (z1-z0)/n
    run = rise/math.tan(math.radians(34))
    m, q = (y0+y1)/2, wide/4
    for i in range(n):
        t = (up+180*i) % 360
        go = 1 if t == 0 else -1
        lane = -q if i % 2 == 0 else q
        if up:
            lane = -lane
        a, b = z0+rise*i, z0+rise*(i+1)
        stairs(x+lane, m-go*run/2, a, b, t, metal, w=w, hand=hand, rails='lr', step=tread)
        if floor:
            ye, yh = (y1, m+run/2) if go > 0 else (y0, m-run/2)
            slab(x-wide/2, min(ye, yh), x+wide/2, max(ye, yh), b, land, .14, metal)


def gabled(w, d, eave, ridge, c, roof, front=(), back=(), left=(), right=(), over=.7, t=.24, base=old, floor=None, holes=(), deep=1.5):
    """A house of tin or plank: a pitched roof whose ridge runs along X. The front is +Y, left is +X."""
    a, b = w/2, d/2
    slab(-a-.2, -b-.2, a+.2, b+.2, fk.FLOOR, floor or yard, deep, base, base, holes=holes)
    fk.room(0, 0, w, d, 0, eave, c, inside, north=front, south=back, east=left, west=right, t=t)
    for s in sides:
        x = s*(a-t/2)
        for q, k in ((t/2, c), (-t/2, inside)):
            face([(x+s*q, -b, eave), (x+s*q, b, eave), (x+s*q, 0, ridge)], k, (s if q > 0 else -s, 0, 0))
        solid(x, 0, eave+(ridge-eave)*.25, t, d*.72, (ridge-eave)*.5)
        solid(x, 0, eave+(ridge-eave)*.72, t, d*.3, (ridge-eave)*.44)
    run, up = b+over, (ridge-eave)*(b+over)/b
    ang, long = math.degrees(math.atan2(up, run)), math.hypot(run, up)
    for s in sides:
        m = Vector((0, s*run/2, ridge-up/2+.1))
        box(*m, w+2*over, long+.06, .12, roof, 0, -s*ang, hard=True)
        with fine():
            for i in range(round(w/3)+1):
                box(-a+w*i/round(w/3), m.y, m.z+.09, .12, long, .08, iron, 0, -s*ang)
            box(0, s*(run-.02), ridge-up+.06, w+2*over, .1, .2, iron)
    with fine():
        box(0, 0, ridge+.2, w+2*over, .5, .08, iron)
        for i in range(round(w/4)+1):                                                   # trusses
            x = -a+t+(w-2*t)*i/round(w/4)
            for s in sides:
                beam((x, s*(b-t), eave-.05), (x, 0, ridge-.12), .12, .16, log)
            box(x, 0, eave-.02, .12, d-2*t, .16, log)
        for s in sides:
            box(0, s*(b+.03), .3, w, .06, .5, base)


def frontage(w, tiers, back, seed):
    """A broken rock face w long over tiers of (foot, top, set back): ribs and cracks from foot to crest, a crest that
    goes up and down, benches with what fell on them, rubble at the foot. The line at the foot is y 0, the face looks
    to +Y; its ends fit those of the next, and its top runs back to `back` at the height of the shelf."""
    rng = random.Random(seed)
    n = round(w/1.25)
    xs = [-w/2+w*i/n for i in range(n+1)]
    calm = lambda i: min(1., 2.*min(i, n-i)/3.)                                             # 0 at both ends
    for k, (z0, z1, y) in enumerate(tiers):
        last = k+1 == len(tiers)
        lo, hi = (-2.1, .35) if last else (-.05, 1.)                                       # how far its crest leaves the line
        crest, v = [], 0.
        for i in range(n+1):
            if rng.random() < .42:                                                         # it breaks in steps, not in waves
                v = rng.uniform(lo, hi)
            crest.append(z1+(v+rng.uniform(-.15, .15))*calm(i))
        rib = []
        for i in range(n+1):
            rib.append((rng.choice((-1.15, -.75, -.3, 0, .1, .3))+rng.uniform(-.15, .15))*calm(i))
        rows = max(2, round((z1-z0)/1.7))
        at = [[Vector((xs[i]+(rng.uniform(-.3, .3) if 0 < i < n else 0), y+rib[i]*(.35+.65*math.sin(math.pi*min(1, .2+j/rows)))-.07*(z1-z0)*j/rows+rng.uniform(-.22, .22)*calm(i),
                       z0+(crest[i]-z0)*(j/rows)+(rng.uniform(-.45, .45) if 0 < j < rows else 0)*calm(i))) for j in range(rows+1)] for i in range(n+1)]
        run = [rng.random() < .09 for _ in range(n)]
        for i in range(n):
            deep = rib[i]+rib[i+1] < -1.3
            for j in range(rows):
                a, b, c, d = at[i][j], at[i+1][j], at[i+1][j+1], at[i][j+1]
                for q in (((a, b, c), (a, c, d)) if rng.random() < .5 else ((a, b, d), (b, c, d))):
                    face(list(q), raw3 if run[i] and j else raw2 if deep or rng.random() < .16 else raw1 if rng.random() < .4 else raw, (0, 1, .1))
        # the bench over it, back to the next lift or into the shelf
        nxt = (back if last else tiers[k+1][2]-1.6)
        mid = [Vector((xs[i], (at[i][-1].y*.45+nxt*.55), (crest[i]*.4+z1*.6 if last else crest[i])+rng.uniform(-.12, .12)*calm(i))) for i in range(n+1)]
        for i in range(n):
            a, b, m, o = at[i][-1], at[i+1][-1], mid[i+1], mid[i]
            e, f = Vector((xs[i+1], nxt, z1 if last else crest[i+1])), Vector((xs[i], nxt, z1 if last else crest[i]))
            for q in ((a, b, m), (a, m, o), (o, m, e), (o, e, f)):
                face(list(q), raw2 if rng.random() < .3 else raw, (0, 0, 1))
        for s in sides:                                                                    # its ends, where no other goes on
            e = at[0 if s < 0 else n]
            deepest = min(nxt, back+2)
            net = [[Vector((s*(w/2+(rng.uniform(.1, 1.1) if 0 < u < 4 and j < rows else 0)), q.y+(deepest-q.y)*u/4, q.z+(rng.uniform(-.4, .4) if 0 < j < rows and u else 0))) for j, q in enumerate(e)] for u in range(5)]
            for m, o in zip(net, net[1:]):
                for j in range(rows):
                    for q in ((m[j], o[j], o[j+1]), (m[j], o[j+1], m[j+1])):
                        face(list(q), raw2 if rng.random() < .4 else raw, (s, 0, 0))
        m = max(2, round(w/4))
        for q in range(m):
            i0, i1 = round(n*q/m), round(n*(q+1)/m)
            top, front = sum(crest[i0:i1+1])/(i1-i0+1), y+sum(rib[i0:i1+1])/(i1-i0+1)*.8-.2
            x0, x1 = xs[i0], xs[i1]
            solid((x0+x1)/2, (front+nxt)/2, (z0+top)/2, x1-x0, front-nxt, top-z0)
            if last:
                solid((x0+x1)/2, (front*.35+nxt*.65), z1-.3, x1-x0, (front-nxt)*.68, .5)
        if k:                                                                              # what fell on the bench below
            for _ in range(max(2, round(w/3.6))):
                r = rng.uniform(.4, 1.1)
                x = rng.uniform(-w/2+1, w/2-1)
                rock(x, y+rng.uniform(.5, 1.5), tiers[k-1][1]-.15+.5*(1-abs(x)*2/w), r*1.3, r, r*.8, rng.uniform(0, 180), rng.uniform(-15, 15), 0, seed*31+_, raw if rng.random() < .7 else raw2, hard=False, n=6)
    # The rubble: fans against the foot, blocks that rolled further.
    for q in range(max(1, round(w/7))):
        x, h, wide, out = -w/2+w*(q+.5)/max(1, round(w/7))+rng.uniform(-1.2, 1.2), rng.uniform(1.2, 2.6), rng.uniform(2., 3.2), rng.uniform(1.1, 1.8)
        wide = min(wide, w/2-abs(x)-.1)
        c = Vector((x, -.5, h))
        ring_ = [Vector((x+wide*math.cos(math.pi*i/7)*rng.uniform(.8, 1.), -.4+(out+.4)*math.sin(math.pi*i/7)*rng.uniform(.8, 1.1), -.3)) for i in range(8)]
        waist = [c*.5+p*.5+Vector((rng.uniform(-.2, .2), rng.uniform(-.1, .3), rng.uniform(-.25, .1))) for p in ring_]
        for a, b, d, e in zip(ring_, ring_[1:], waist[1:], waist):
            for tri in ((a, b, d), (a, d, e), (e, d, c)):
                face(list(tri), raw2 if rng.random() < .45 else raw, (0, 1, 1))
        solid(x, .1, h*.25-.1, wide*1.3, 1.2, h*.5)
    for i in range(round(w/2.3)):
        r = rng.uniform(.35, 1.15)
        rock(-w/2+1+2.2*i+rng.uniform(-.6, .6), rng.uniform(.5, 1.7), -.2, r*1.3, r, r*.85, rng.uniform(0, 180), rng.uniform(-14, 14), 0, seed*17+i, raw if i % 3 else raw2, hard=r > .8, n=6)


@piece('Quarry face of Chalk Pass, 16 m long: broken chalk in two lifts, 14 m, a bench between them and rubble at its foot')
def chalk_face():
    frontage(16, [(-1.6, 7.4, 0), (7.4, 14.05, -2.8)], -8.6, 11)


@piece('Quarry face of Chalk Pass, 16 m long, in three lifts')
def chalk_step():
    frontage(16, [(-1.6, 4.4, 0), (4.4, 9.6, -2.2), (9.6, 14.05, -4.4)], -8.6, 12)


@piece('Quarry face of Chalk Pass, 8 m long: closes a gap')
def chalk_end():
    frontage(8, [(-1.6, 7.4, 0), (7.4, 14.05, -2.8)], -8.6, 13)


@piece('Quarry face of Chalk Pass, 16 m long, split by a chute: rough, with much rubble')
def chalk_rough():
    frontage(16, [(-1.6, 8.8, 0), (8.8, 14.05, -2.8)], -8.6, 14)


def crag(bands, seed):
    """Rock that stands out of a slope of 43 degrees (the walls of the gorge): bands of layers, each (x from, x to, foot,
    height), its ends and its top going back into the slope. y 0 is where the slope passes height 0."""
    rng = random.Random(seed)
    lie = lambda z: -z/.95                                                                 # the slope at height z
    for k, (xa, xb, z0, h) in enumerate(bands):
        n = max(4, round((xb-xa)/1.7))
        c1, c2 = ((gorge, gorge2), (gorge2, gorge), (gorge3, gorge))[k % 3]
        front, top, gap = [], [], 0.
        for i in range(n+1):
            t = abs(2*i/n-1)
            env = max(0., 1-t**3.2)
            gap = rng.uniform(-1.3, -.5) if rng.random() < .22 else gap*.3+rng.uniform(-.25, .5)
            front.append(lie(z0)+(-.25+gap)*env-2.2*(1-env))
            top.append(max(.25, h*(.18+.82*env)*rng.uniform(.72, 1.08)))
        xs = [xa+(xb-xa)*i/n+(rng.uniform(-.45, .45) if 0 < i < n else 0) for i in range(n+1)]
        rows = [[Vector((xs[i]*.96+(xa+xb)*.02, front[i]-2.6, z0-3.6)), Vector((xs[i], front[i]+rng.uniform(0, .5), z0-rng.uniform(.1, .9))), Vector((xs[i]+rng.uniform(-.2, .2), front[i]+rng.uniform(-.1, .45), z0+top[i]*rng.uniform(.35, .6))),
                 Vector((xs[i], front[i]-rng.uniform(.15, .6), z0+top[i])), Vector((xs[i], lie(z0+top[i]+.4)*.5+front[i]*.5-.3, z0+top[i]+rng.uniform(.15, .5))), Vector((xs[i], lie(z0+top[i]+1.2)-1.2, z0+top[i]+.7))] for i in range(n+1)]
        for a, b in zip(rows, rows[1:]):
            for j in range(5):
                up = (0, 1, -.4) if j < 1 else (0, 1, .1) if j < 3 else (0, .2, 1)
                c = (c1 if rng.random() < .8 else c2) if j < 3 else (gorge3 if rng.random() < .55 else c1)
                for q in (((a[j], b[j], b[j+1]), (a[j], b[j+1], a[j+1])) if rng.random() < .5 else ((a[j], b[j], a[j+1]), (b[j], b[j+1], a[j+1]))):
                    face(list(q), c, up)
        m = max(1, round((xb-xa)/5))
        for q in range(m):
            i0, i1 = round(n*q/m), round(n*(q+1)/m)
            f, u = sum(front[i0:i1+1])/(i1-i0+1), sum(top[i0:i1+1])/(i1-i0+1)
            back = lie(z0+u)-1.
            solid((xs[i0]+xs[i1])/2, (f+back)/2, z0+u/2-.5, xs[i1]-xs[i0], f-back, u+1.)
        for i in range(max(1, round((xb-xa)/6))):                                          # loose rocks on its ledge
            r, x = rng.uniform(.5, 1.3), rng.uniform(xa+2, xb-2)
            i0 = min(n, max(0, round((x-xa)/(xb-xa)*n)))
            rock(x, front[i0]-1.1, z0+top[i0]-.1, r*1.4, r, r*.8, rng.uniform(0, 180), rng.uniform(-14, 14), 0, seed*13+k*7+i, c1, hard=False, n=6)


@piece('A buttress in the wall of Spindle\'s gorge, 26 m wide and 15 m high, in broken layers')
def gorge_a():
    crag([(-13, 9, -1., 4.6), (-8, 12, 4.4, 3.2), (-10.5, 4, 8.2, 4.), (-3, 7.5, 12.6, 2.6)], 301)


@piece('Two ribs of rock in the wall of the gorge, 18 m wide and 11 m high')
def gorge_b():
    crag([(-9, 1.5, -1., 3.4), (-1, 9, .6, 5.), (-7.5, 3, 3.4, 4.2), (0, 7, 7.6, 3.2)], 302)


@piece('A ledge of rock in the wall of the gorge, 12 m wide and 6 m high')
def gorge_c():
    crag([(-6, 5, -.8, 3.), (-4, 6, 2.9, 2.8)], 303)


@piece('The rim of the gorge breaks off, 22 m wide and 5 m high')
def gorge_rim():
    crag([(-11, 3, -.6, 3.8), (-2, 11, -1.4, 3.), (-6, 6.5, 3.6, 1.8)], 304)


@piece('A bluff of red sandstone, 16 m long and 9 m high, layer on layer')
def bluff():
    rng = random.Random(21)
    z, y = -2., 0.
    for k, (h, c) in enumerate(((2.8, redrock2), (1.5, redrock), (2.4, redrock2), (1.1, sandcap), (2.1, redrock), (1.3, sandcap))):
        n = 7
        pts = [(-8, y)]+[(-8+16*i/n+rng.uniform(-.7, .7), y+rng.uniform(-1.5, .9)) for i in range(1, n)]+[(8, y)]
        for i in range(n):
            (x0, a), (x1, b) = pts[i], pts[i+1]
            m = ((x0+x1)/2+rng.uniform(-.3, .3), (a+b)/2+rng.uniform(-.1, .35))
            zm = z+h*rng.uniform(.4, .6)
            for f in ([(x0, a, z), (x1, b, z), (*m, zm)], [(x1, b, z), (x1, b-.12, z+h), (*m, zm)], [(x1, b-.12, z+h), (x0, a-.12, z+h), (*m, zm)], [(x0, a-.12, z+h), (x0, a, z), (*m, zm)]):
                face(f, c, (0, 1, 0))
            face([(x0, a-.12, z+h), (x1, b-.12, z+h), (x1, -8., z+h), (x0, -8., z+h)], sandcap if k % 2 else redrock, (0, 0, 1))
            face([(x0, a, z), (x1, b, z), (x1, -3., z), (x0, -3., z)], redrock2, (0, 0, -1))
        solid(0, y-4.1, z+h/2, 16, 7.6+y*.9, h)
        for s in sides:
            face([(s*8, y, z), (s*8, y-.12, z+h), (s*8, -8, z+h), (s*8, -8, z)], c, (s, 0, 0))
        z, y = z+h, y-(.45 if k % 2 else -.15)-rng.uniform(.1, .5)
    for i in range(8):
        s = rng.uniform(1., 2.4)
        rock(-7+2*i, .9+rng.uniform(0, 1.6), -.3, s, s*.8, s*.6, rng.uniform(0, 180), rng.uniform(-12, 12), 0, 210+i, redrock if i % 2 else redrock2, hard=s > 1.6, n=6)


def in_red(f):
    """What crossings.py builds of grey scree, in the red rock of the League."""
    names = dict(lichen=redrock, lichen2=sandcap, shale=redrock2)
    old = {k: getattr(crossings, k) for k in names}
    for k, v in names.items():
        setattr(crossings, k, v)
    f()
    for k, v in old.items():
        setattr(crossings, k, v)


@piece('Two great blocks of red sandstone and what broke off them, 32 by 18 m, 8 m high')
def redstone_a():
    in_red(crossings.boulder_a)


@piece('Three blocks of red sandstone on one another, 36 by 16 m, 9 m high')
def redstone_b():
    in_red(crossings.boulder_b)


@piece('Blocks of chalk on the yard, four on the ground and two on them, 6 m: full cover')
def chalk_blocks():
    rng = random.Random(31)
    for x, y, z, w, d, h in ((-2.1, -.8, 0, 2., 1.5, 1.5), (0, -.8, 0, 2., 1.5, 1.4), (2.1, -.75, 0, 1.9, 1.5, 1.5), (-1.2, .8, 0, 2.6, 1.4, 1.45), (1.6, .8, 0, 2.4, 1.4, 1.5), (-1., -.6, 1.52, 2.2, 1.5, 1.3), (1.4, -.2, 1.52, 2., 1.5, 1.2)):
        box(x, y, z+h/2+.1, w, d, h, chalk if rng.random() < .7 else chalk2, rng.uniform(-3, 3), bevel=.06, hard=True)
        for k in sides:
            if z == 0:
                box(x+k*w*.3, y, .06, .16, d+.2, .12, log)
        with fine():
            bar((x-.12, y, z+h+.1), (x-.12, y, z+h+.3), .025, iron, 5)
            bar((x+.12, y, z+h+.1), (x+.12, y, z+h+.3), .025, iron, 5)
            bar((x-.12, y, z+h+.3), (x+.12, y, z+h+.3), .025, iron, 5)
            box(x-w*.2, y+d/2+.01, z+h*.6, .4, .02, .25, red)


@piece('One sawn block of chalk on two timbers, 2.4 m: low cover')
def chalk_block():
    for k in sides:
        box(k*.7, 0, .06, .16, 1.5, .12, log)
    box(0, 0, .68, 2.4, 1.3, 1.1, chalk, bevel=.06, hard=True)
    with fine():
        box(.4, .66, .8, .5, .02, .3, red)


@piece('Half of a footbridge on a steel truss, 20 m: 0 is the bank, its far end meets the other half in the middle')
def gallery():
    L, deep = 20., 1.9
    slab(-1.45, -.6, 1.45, L, 0, tread, .12, gallery_c)
    for s in sides:
        x = s*1.45
        for z in (-.2, -deep):
            box(x, L/2, z, .2, L, .24, gallery_c)
        for i in range(8):
            y0, y1 = L*i/8, L*(i+1)/8
            beam((x, y0, -.25), (x, (y0+y1)/2, -deep), .11, .11, gallery_c)
            beam((x, (y0+y1)/2, -deep), (x, y1, -.25), .11, .11, gallery_c)
        beam((x, 7.2, -6.5), (x, 13.4, -deep), .28, .3, gallery_c)                       # its post and strut on the bench of the rock
        beam((x, 7.2, -6.6), (x, 7.2, -.2), .24, .24, gallery_c)
        solid(x, 7.2, -3.4, .3, .3, 6.4)
        box(x, 7.2, -6.6, .7, .8, .5, concrete)
        fk.rail([(s*1.42, 0), (s*1.42, L)], 0, ochre, every=2.5)
        fk.block(s*1.62, -.3, -.4, 3.4, .26, .26, gallery_c)                             # the gate at the bank
        solid(s*1.5, L/2, -1, .2, L, 1.8)
    box(0, -.3, 3.3, 3.5, .3, .3, gallery_c)
    with fine():
        for i in range(9):
            beam((-1.45, L*i/8, -deep), (1.45, L*i/8, -deep), .1, .1, gallery_c)
            if i < 8:
                beam((-1.45, L*i/8, -deep), (1.45, L*(i+1)/8, -deep), .07, .07, gallery_c)
        for i in range(5):                                                               # the slack cable under the rail
            a, b = 4*i, 4*(i+1)
            pts = [(1.62, a, -.3), (1.66, a+1, -.8), (1.66, a+2, -.95), (1.66, a+3, -.8), (1.62, b, -.3)]
            for p, q in zip(pts, pts[1:]):
                bar(p, q, .035, black, 4)
        box(0, -.3, 3.06, .8, .2, .1, lamp)
        for s in sides:
            box(s*1.62, -.45, 1.7, .3, .06, .4, ochre)


@piece('Scale cabin of Chalk Pass: a tin house on the quarry shelf, a covered stair of 13 m under it down to the road')
def scale_cabin():
    a, b, D = 12., 7., 13.3
    X, W = -6.6, 4.4                                                                    # the stairwell, before the front
    gabled(24, 14, 3.5, 5.9, tin, tinroof, front=[door(6.6, w=1.8), door(-7.6, leaf=metal), window(0, 3.4), window(-3.8, 2.4), window(10.2, 1.8)],
           back=[door(6, leaf=metal), window(-2, 2.6), window(-8, 2.6), window(9, 2.)], left=[window(-3.6, 2.4), window(3, 2.4)], right=[window(5, 2.), door(-2.4, leaf=metal)], floor=plank)
    # `at` runs right as seen from outside: the stairwell's door is at x -6.6 of the front.
    fk.wall((X+W/2+.3, b+.05), (X+W/2+.3, b+9.6), -D, D+2.7, concrete, inside, [window(2.4, 1.6, D+1, 1.1), window(-1, 1.2, 4.2, 1.6), window(1.5, 1.2, 9.4, 1.6)], .3)
    fk.wall((X-W/2-.3, b+9.6), (X-W/2-.3, b+.05), -D, D+2.7, concrete, inside, [window(-2.4, 1.6, D+1, 1.1), window(0, 1.2, 6.8, 1.6)], .3)
    fk.wall((X+W/2+.45, b+9.75), (X-W/2-.45, b+9.75), -D, D+2.7, concrete, inside, [door(0, w=1.8, h=2.5), window(0, 1.4, 5.2, 1.2), window(0, 1.4, 10.4, 1.2), window(0, 2.4, D+1, 1.1)], .3)
    fk.block(X, b+.1, -D, -.3, W+.6, .3, concrete)
    slab(X-W/2-.4, b, X+W/2+.4, b+9.9, -D, yard, 1.2, concrete)
    flights(X, b+.2, b+9.5, -D, 0, 5, wide=W, up=180)
    slab(X-W/2-.1, b-.3, X+W/2+.1, b+1.95, fk.FLOOR, tread, .2, metal)
    box(X, b+4.9, 3.5, W+1.4, 10.6, .12, tinroof, 0, -8, hard=True)
    fk.rail([(X-W/2+.1, b+2.75), (X-.1, b+2.75)], fk.FLOOR, ochre)
    with fine():
        for z in (-8.2, -2.8):
            box(X, b+9.5, z, 1., .2, .1, lamp)
        box(X, b+9.95, -D+3., 2.6, .1, .5, ochre)
        letters('CHALK PASS', X, b+10.02, -D+3., .42, 0, dark)
        for z in range(5):
            box(X+W/2+.5, b+5, -D+1.2+2.68*z, .1, 9.4, .14, gallery_c)
    # Inside: the weigh room and the office, a stove, the ledgers; the great dial looks out of the front.
    fk.wall((1.4, -6.8), (1.4, 2.6), .08, 3.2, inside, inside, [door(2.2, h=2.3)], .16)
    fk.wall((-6.4, -1.6), (-1., -1.6), .08, 3.2, inside, inside, (), .16)
    fk.block(6.4, 1.2, .08, 1.12, 4.4, .7, drab)
    box(6.4, 1.2, 1.16, 4.6, .9, .08, plank)
    desk(8.6, -5.6, 0, 3., screens=1)
    desk(-4., -5.9, 0, 2.6, screens=2)
    cabinet(-9.6, -6.2, 0, 1.2, 2.), cabinet(-10.9, -6.2, 0, 1.2, 1.7, c=pale)
    rack(-10.9, -3.2, 90, 2.8, 7)
    rack(3.4, -6.1, 0, 2.6, 8)
    lathe(-1.2, 5.2, [(.4, .08), (.4, 1.1), (.13, 1.2), (.11, 6.6)], iron, 12)
    solid(-1.2, 5.2, .7, .8, .8, 1.2)
    fk.block(10.4, 4.4, .08, .5, 1., 2.1, canvas)
    m = Vector((2.2, b+.62, 4.1))
    for i in range(20):                                                                  # the dial
        p, q = (Vector((1.25*math.sin(math.tau*(i+k)/20), 0, 1.25*math.cos(math.tau*(i+k)/20))) for k in (0, 1))
        face([m, m+p, m+q], shell, (0, 1, 0))
        face([m+p, m+q, m+q-Vector((0, .3, 0)), m+p-Vector((0, .3, 0))], dark, p+q)
        with fine():
            if i % 2 == 0:
                box(m.x+p.x*.84, m.y+.01, m.z+p.z*.84, .08, .02, .2, dark, 0, 0, math.degrees(math.atan2(p.x, p.z)))
    beam(m+Vector((-.1, .04, -.2)), m+Vector((.6, .04, .75)), .07, .03, red)
    box(2.2, b+.3, 4.1, .5, .5, 2.4, iron)
    with fine():
        for x in (-8, -2, 4.5, 9):
            box(x, -2.5, 3.3, 1.8, .3, .1, lamp)
        bar((10.6, -5, 5.0), (10.6, -5, 9.5), .05, iron, 5)
        for z in (7.4, 8.6):
            box(10.6, -5, z, 1.4, .05, .05, iron)
    fk.point('door', 7.6, b+.05, .08)
    fk.point('door.2', 6, -b-.05, .08, 180)
    fk.point('door.3', -a-.05, 2.4, .08, 270)
    fk.point('door.4', X, b+9.95, -D)
    fk.point('capture', -3., 1.4, .08)
    fk.point('work.1', 6.4, -.2, .08)
    fk.point('work.2', -4., -4.6, .08, 180)
    fk.point('post.1', -1., 8.6, 0)


@piece('Block lift of Chalk Pass: a truck bay and stores in the foot of the quarry face, a stair and a derrick to the shelf 12 m over it')
def quarry_lift():
    a, b, F, T = 8.5, 8., 6.2, 12.4
    fk.footing(-a, -b, a, b, old, yard, lip=.2)
    front = [bay(-2.6, shutter=shut), door(5.4, leaf=metal), window(4.6, 3., F+1.1, 1.2), window(-1, 3., F+1.1, 1.2), window(-5.6, 2.2, F+1.1, 1.2)]
    fk.room(0, 0, 2*a, 2*b, 0, T-.3, concrete, inside, north=front, east=[window(5, 2., 2.4, 1.2)], west=[window(-5, 2., 2.4, 1.2)], t=.4)
    # `at` runs right as seen from outside: the bay is at x 2.6 of the front, the door at -5.4.
    slab(-a+.3, -b+.3, a-.3, b-.3, F, yard, .3, inside, holes=[(-8.1, -7.5, -4.3, .6)])
    slab(-a, -b, a, b, T, yard, .3, inside, holes=[(-8.1, -7.5, -4.3, .6)])
    slab(-a, -b-4.5, a, -b, T, old, .5, old)                                            # on to the shelf
    for s in sides:
        fk.block(s*a*.98, 0, T, T+1.1, .3, 2*b, concrete)
    for x0, x1 in ((-8.5, -1.4), (6.6, 8.5)):
        fk.block((x0+x1)/2, b-.15, T, T+1.1, x1-x0, .3, concrete)
    fk.rail([(-1.4, b-.15), (.2, b-.15)], T, ochre), fk.rail([(5., b-.15), (6.6, b-.15)], T, ochre)
    flights(-6.2, -7.5, .6, .08, T, 4, wide=3.8, up=0)
    fk.rail([(-4.2, .65), (-8.1, .65)], F, ochre), fk.rail([(-4.25, .65), (-4.25, -5.6)], F, ochre)
    fk.rail([(-4.2, .65), (-8.1, .65)], T, ochre), fk.rail([(-4.25, .65), (-4.25, -5.6)], T, ochre)
    box(-6.2, -3.4, T+2.7, 4.4, 8.8, .12, tinroof, 0, 4, hard=True)                      # a roof over the stairhead
    for x in (-8.2, -4.2):
        for y in (-7.4, .6):
            fk.block(x, y, T, T+2.7+(.2 if y < 0 else -.2), .14, .14, iron)
    # The motor house and its derrick.
    fk.room(4.4, -4.6, 7, 6, T, 3.1, tin, inside, west=[door(0, leaf=metal)], north=[window(0, 4., 1.1, 1.2)], east=[window(0, 2., 1.1, 1.2)], t=.2)
    slab(.7, -7.9, 8.1, -1.3, T+3.25, tinroof, .16, inside)
    fk.block(5., -5., T, T+1.3, 2.2, 2.6, drab, bevel=.05)
    lathe(5., -3.2, [(.5, T), (.5, T+.9), (.7, T+.95), (.7, T+1.15), (0, T+1.15)], iron, 12)
    m = Vector((2.6, 3.4, T))
    fk.block(m.x, m.y, T, T+.5, 2.4, 2.4, old)
    lattice(m.x, m.y, T+.5, T+9.5, 1.3, .7, 4, ochre, .09)
    solid(m.x, m.y, T+3, 1.1, 1.1, 5.6)
    tip = Vector((2.6, 14.6, T+7.4))
    for s in sides:
        beam(m+Vector((s*.45, .4, 1.6)), tip+Vector((s*.12, 0, 0)), .16, .2, ochre)
    with fine():
        for i in range(9):
            p, q = m+Vector((-.45, .4, 1.6)), tip+Vector((-.12, 0, 0))
            u, v = m+Vector((.45, .4, 1.6)), tip+Vector((.12, 0, 0))
            beam(p+(q-p)*i/9, u+(v-u)*(i+1)/9, .08, .08, ochre)
    bar(m+Vector((0, 0, 9.4)), tip, .04, wire), bar(m+Vector((0, 0, 9.4)), (4.6, -4.6, T+3.2), .04, wire)
    bar(tip, (tip.x, tip.y, 4.6), .035, wire)
    box(tip.x, tip.y, 4.5, .4, .3, .5, red)
    with fine():
        for s in sides:
            for k in sides:
                bar((tip.x, tip.y, 4.3), (tip.x+s*.8, tip.y+k*.4, 3.5), .02, wire, 4)
    box(tip.x, tip.y, 2.9, 2.2, 1.4, 1.2, chalk, bevel=.05)
    # The bay: a kerb, the counter, shelves; over it a store of saw blades and rope.
    fk.block(-.6, 2.4, .08, 3.6, .22, 7., inside)
    for x, y, q, n in ((7.4, -1.4, 90, 1), (7.4, -5., 90, 2), (3.6, -7.2, 0, 3), (.2, -7.2, 0, 4)):
        rack(x, y, q, 3.2, n)
    fk.block(-4.4, 4.8, .08, 1.12, 3.4, .7, drab)
    box(-4.4, 4.8, 1.16, 3.6, .9, .08, plank)
    with fine():
        box(-5.2, 4.8, 1.4, .5, .08, .4, screen)
        for y in (-4, 3):
            box(3, y, F-.36, 2., .3, .1, lamp), box(0, y, T-.36, 2., .3, .1, lamp)
        for s in sides:
            box(2.6+s*1.4, 2., .1, .24, 11., .03, ochre)
            box(2.6+s*2.9, b+.04, 2.4, .3, .08, 3.6, ochre)
    fk.block(1.6, 1., F, F+2.6, .2, 9., inside)
    rack(4.6, -6.9, 0, 3.4, 5, F), rack(7.2, 1., 90, 3.2, 6, F)
    for i in range(3):
        lathe(-2.6+.02*i, 5.6, [(.2, F+.3*i), (1., F+.02+.3*i), (1., F+.26+.3*i), (.2, F+.28+.3*i)], rope if i % 2 else wire, 14)
    solid(-2.6, 5.6, F+.45, 1.6, 1.6, .9)
    fk.point('bay', 2.6, b+.05, .08)
    fk.point('door', -5.4, b+.05, .08)
    fk.point('door.2', -1.6, -b-.2, T, 180)
    fk.point('stock.1', 6.2, -1.4, .08, 90)
    fk.point('stock.2', 6.2, -5., .08, 90)
    fk.point('work.1', -4.4, 6.2, .08, 180)
    fk.point('post.1', -3, 6.8, T)
    fk.point('post.2', 4.2, 6.6, F)
    fk.point('roof', 6.4, 5.6, T)


@piece('A wayside shelter, 12 by 6 m: three walls to the chest, a tin roof, a bench and a stove')
def shelter():
    fk.footing(-6, -3, 6, 3, old, yard, lip=.2)
    fk.wall((-5.85, -2.85), (5.85, -2.85), 0, 3.2, stone, stone, [window(-3, 3., 1.15, 1.), window(3, 3., 1.15, 1.)], .3)
    fk.wall((5.85, -3), (5.85, 1.2), 0, 3.2, stone, stone, [window(.2, 1.6, 1.15, 1.)], .3)
    fk.wall((-5.85, 1.2), (-5.85, -3), 0, 3.2, stone, stone, [window(-.2, 1.6, 1.15, 1.)], .3)
    for x in (-5.8, 0, 5.8):
        fk.block(x, 2.7, 0, 3.7, .18, .18, iron)
    box(0, 0, 3.5, 12.9, 7., .12, rustroof, 0, 6, hard=True)
    with fine():
        for i in range(7):
            box(-6+2*i, 0, 3.6, .1, 7., .08, iron, 0, 6)
        box(0, 1, 3.36, 2., .3, .08, lamp)
        box(-4.6, 3.46, 3.6, 2.4, .06, .5, ochre)
    box(0, -2.3, .5, 6., .5, .08, plank)
    for x in (-2.6, 0, 2.6):
        box(x, -2.3, .27, .12, .44, .4, log)
    solid(0, -2.3, .3, 6., .5, .5)
    lathe(4.8, -1.8, [(.34, .08), (.34, .9), (.11, 1.), (.09, 4.4), (.18, 4.45), (0, 4.6)], iron, 10)
    solid(4.8, -1.8, .55, .68, .68, .9)
    fk.block(-4.4, .4, .08, 1.1, 1.8, .9, drab, bevel=.04)
    fk.point('post.1', -3, -1.4, .08, 180)
    fk.point('post.2', 3, -1.4, .08, 180)


# ---- Y1, Spindle: the bridge over the wash ------------------------------------------------------------------------------

@piece('Trestle of Spindle: a V of steel, 27 m high, that spreads from one foot to 54 m of deck; the middle of the deck is 32 m over 0')
def viaduct():
    H, half, w = 27.0, 26., 5.6
    fk.tier(0, 0, -8, 0, 16, 9, 15, 8.4, concrete)
    fk.tier(0, 0, 0, 2.6, 13, 7.4, 9, 6., concrete)
    foot = lambda s, k: Vector((s*w*.62, k*2.0, 2.4))
    top = lambda s, k: Vector((s*w, k*half, H))
    mid = lambda s, k, t: foot(s, k)+(top(s, k)-foot(s, k))*t
    # The inner chords: from the same foot, nearer the middle, so that each leg is a truss of its own.
    inn = lambda s, k, t: Vector((s*(w*.62+w*.38*t), k*(1.+(half*.52-1.)*t), 2.4+(H-2.4)*t))
    for k in sides:
        for s in sides:
            beam(foot(s, k), top(s, k), .9, 1., iron)
            beam(inn(s, k, 0), inn(s, k, 1), .7, .8, iron)
            for i in range(5):
                t0, t1 = i/5, (i+1)/5
                beam(mid(s, k, t0), inn(s, k, t1), .3, .34, iron)
                beam(inn(s, k, t1), mid(s, k, t1), .3, .34, iron)
            a, b = foot(s, k), top(s, k)
            for q in range(4):
                p = a+(b-a)*(q+.5)/4
                t = math.degrees(math.atan2((b-a).z, abs((b-a).y)))
                solid(p.x, p.y, p.z, 1., (b-a).length/4, 1.1, 0, k*t)
        for i in range(1, 6):
            t = i/5
            for f in (mid, inn):
                beam(f(-1, k, t), f(1, k, t), .34, .4, iron)
            with fine():
                beam(mid(-1, k, t-.2), mid(1, k, t), .22, .22, iron)
                beam(mid(1, k, t-.2), mid(-1, k, t), .22, .22, iron)
    for s in sides:                                                                       # the cap under the trusses of the deck
        box(s*w, 0, H+.2, .7, 2*half+1, .5, iron)
        solid(s*w, 0, H+.2, .7, 2*half+1, .5)
    with fine():
        for s in sides:
            for i in range(14):
                box(s*(w*.62+.5), 2.6, 2.7+.4*i, .06, .5, .05, ochre)
        box(0, 3.4, 1.8, 2.4, .1, .8, ochre)
        letters('SPINDLE', 0, 3.47, 1.8, .7, 0, dark)
    fk.disc_solid(0, 0, 3.4, 2.4, 6., 8)


@piece('Stair tower of Spindle, 32 m of steel: ten flights from the wash to the road')
def stair_tower():
    Z, a, b = 32., 2.3, 4.6
    fk.block(0, 0, -1.6, .1, 6.4, 11, old)
    for sx in sides:
        for sy in sides:
            box(sx*a, sy*b, Z/2+.6, .26, .26, Z+1.2, gallery_c)
            for i in range(4):
                solid(sx*a, sy*b, 4+8*i, .28, .28, 8)
        for i in range(10):
            z0, z1 = 3.2*i, 3.2*(i+1)
            k = 1 if i % 2 else -1
            with fine():
                beam((sx*a, -k*b, z0), (sx*a, k*b, z1), .1, .1, gallery_c)
            box(sx*a, 0, z1-.22, .14, 2*b, .2, gallery_c)
    for i in range(10):
        for s in sides:
            box(0, s*b, 3.2*(i+1)-.22, 2*a, .14, .2, gallery_c)
    flights(0, -b, b, .1, Z, 10, wide=4.2, up=0)
    for i in range(10):                                                                  # rails at the landings
        z, s = .1+(Z-.1)*(i+1)/10, 1 if i % 2 == 0 else -1
        y = s*(b-.02)
        if i < 9:
            fk.rail([(-2.1, s*2.7), (-2.1, y), (2.1, y), (2.1, s*2.7)], z, ochre)
    slab(-2.1, -b, 2.1, -2.4, Z, tread, .14, metal)
    fk.rail([(2.1, -2.4), (2.1, -b)], Z, ochre), fk.rail([(-2.1, -2.4), (-2.1, -b)], Z, ochre)
    fk.rail([(-2.1, -2.35), (0., -2.35)], Z, ochre)
    box(0, -1., Z+3., 5.4, 8.4, .1, tinroof, 0, 4, hard=True)
    with fine():
        for i in range(0, 10, 2):
            box(0, b, 3.2*i+2.6, .8, .14, .1, lamp)
    fk.point('door', 0, b+.3, .1)


@piece('Salvage hall of Spindle: canvas over steel hoops, 36 by 21 m, wreck and freight boxes under it, a walk over the boxes')
def salvage_hall():
    a, sec = 18., [(10.5, 0.), (9.9, 3.7), (6.8, 6.5), (0, 7.8), (-6.8, 6.5), (-9.9, 3.7), (-10.5, 0.)]
    slab(-a-.3, -10.8, a+.3, 10.8, fk.FLOOR, deckc, 1.4, old, old)
    gap = {0: (-9., -3.), 5: (3., 9.)}                                                   # open bays: at the front left, at the back right
    for k, ((y0, z0), (y1, z1)) in enumerate(zip(sec, sec[1:])):
        long, m = math.hypot(y1-y0, z1-z0), Vector((0, (y0+y1)/2, (z0+z1)/2))
        s = 1 if y0+y1 > 0 else -1
        t = -s*math.degrees(math.atan2(abs(z1-z0), abs(y1-y0)))
        runs = [(-a, a)] if k not in gap else [(-a, gap[k][0]), (gap[k][1], a)]
        for x0, x1 in runs:
            n = max(1, round((x1-x0)/4))
            for i in range(n):
                p, q = x0+(x1-x0)*i/n, x0+(x1-x0)*(i+1)/n
                mid = (p+q)/2
                sag = Vector((0, s*.12*min(1, abs(z1-z0)), .1))
                for (u, du), (v, dv) in (((p, 0), (mid, 1)), ((mid, 1), (q, 0))):
                    f = [Vector((u, y0, z0))-sag*du, Vector((v, y0, z0))-sag*dv, Vector((v, y1, z1))-sag*dv, Vector((u, y1, z1))-sag*du]
                    c = canvas if (i*5+k*3) % 7 else blanket
                    face(f, c, (0, y0+y1, z0+z1))
                    face([g*1-Vector((0, s*.03, .03)) for g in f], c, (0, -y0-y1, -z0-z1))
            solid((x0+x1)/2, m.y, m.z, x1-x0, long, .16, 0, t)
        for i in range(10):
            x = -a+4*i
            beam((x, y0, z0), (x, y1, z1), .16, .2, iron)
    for y, zz in ((9.95, 3.75), (0, 7.75), (-9.95, 3.75)):
        beam((-a, y, zz), (a, y, zz), .12, .14, iron)
    ends = {1: [bay(2.8, 5.2, 3.4), dict(at=-6.2, w=1.6, lo=0, hi=2.5, frame=True, pane=None)], -1: [dict(at=6., w=1.7, lo=2.9, hi=3.6, frame=False, pane=None), door(-2.5, h=2.5)]}
    for s in sides:                                                                       # the ends, canvas on a frame
        x = s*(a-.1)
        fk.wall((x, -9.6*s), (x, 9.6*s), 0, 3.6, canvas, canvas, [o for o in ends[s] if o['hi'] <= 3.6], .1)
        strips = [(9.6, 3.6, 3.6, 6.7, 3.6, 6.4), (6.7, 3.6, 6.4, 0, 3.6, 7.7), (0, 3.6, 7.7, -5.15, 3.6, 6.7), (-5.15, 5.4 if s < 0 else 3.6, 6.7, -6.85, 5.4 if s < 0 else 3.6, 6.25), (-6.85, 3.6, 6.25, -9.6, 3.6, 3.6)]
        for y0, u0, z0, y1, u1, z1 in strips:
            for q, o in ((0, s), (.04, -s)):
                face([(x-s*q, y0, u0), (x-s*q, y1, u1), (x-s*q, y1, z1), (x-s*q, y0, z0)] if z0 > u0 and z1 > u1 else
                     ([(x-s*q, y0, u0), (x-s*q, y1, u1), (x-s*q, y1, z1)] if z1 > u1 else [(x-s*q, y0, u0), (x-s*q, y1, u1), (x-s*q, y0, z0)]), canvas, (o, 0, 0))
        if s > 0:
            solid(x, 0, 5.3, .12, 13.6, 3.4)
    solid(-a+.1, 0, 6.4, .12, 13., 1.8), solid(-a+.1, 1.4, 4.5, .12, 13.4, 1.9)
    # Boxes that make rooms of it; a walk over them from the left end's stair to a flight down inside.
    def freightbox(x, y, turn, c, z=.08):
        r = fk._turned(turn)
        box(x, y, z+1.3, 6., 2.5, 2.6, c, turn, bevel=.04, hard=True)
        with fine():
            for i in range(9):
                for k in sides:
                    p = r @ Vector((-2.6+.65*i, k*1.27, 0))
                    box(x+p.x, y+p.y, z+1.3, .12, .06, 2.4, c, turn)
            for k in (-.55, .55):
                p = r @ Vector((3.03, k, 0))
                box(x+p.x, y+p.y, z+1.3, .04, .06, 2.2, iron, turn)
    freightbox(-13.4, -6., 0, drab), freightbox(-7.2, -6., 0, ochre), freightbox(-2.6, -4.2, 90, prefab2)
    freightbox(4.4, 3.2, 0, rusty), freightbox(4.6, 3.3, 0, drab, 2.7), freightbox(10.8, 3.2, 0, plate), freightbox(-10.2, 4.8, 90, drab)
    slab(-17.8, -7.3, -1.4, -4.7, 2.9, tread, .14, metal)
    slab(-3.9, -4.7, -1.4, -1.1, 2.9, tread, .14, metal)
    fk.rail([(-17.7, -4.75), (-3.95, -4.75), (-3.95, -1.15), (-3.6, -1.15)], 2.9, ochre), fk.rail([(-1.45, -1.1), (-1.45, -7.25), (-17.7, -7.25)], 2.9, ochre)
    stairs(-2.6, -1.1+2.82/math.tan(math.radians(34)), .08, 2.9, 180, metal, w=1.5, hand=ochre, step=tread)
    slab(-a-2.2, -7.2, -a+.4, -4.7, 2.9, tread, .14, metal)
    stairs(-a-1.2, -4.7+2.9/math.tan(math.radians(34)), 0, 2.9, 180, metal, w=1.7, hand=ochre, step=tread)
    fk.rail([(-a-2.15, -4.7), (-a-2.15, -7.15), (-a+.2, -7.15)], 2.9, ochre)
    for y in (-7., -4.9):
        fk.block(-a-2., y, -1, 2.74, .14, .14, iron)
    # A map table where the salvage is shared out, benches, an engine on its stand, racks.
    fk.block(-5.6, .4, .08, 1., 2.6, 1.5, dark)
    box(-5.6, .4, 1.05, 2.8, 1.7, .08, metal), box(-5.6, .4, 1.1, 2.3, 1.2, .02, paper)
    desk(-13.4, 8., 180, 3., screens=2)
    rack(8., -8.4, 0, 3.6, 1), rack(12.2, -8.4, 0, 3.6, 2), rack(-3., 8.4, 0, 3.2, 3)
    fk.block(12.6, -2.6, .08, .6, 3.2, 1.4, iron)
    for i in range(6):
        lathe(11.4+.5*i, -2.6, [(.3, .7), (.62, .9), (.62, 1.5), (.3, 1.7), (0, 1.7)], (dark, iron, rusty)[i % 3], 10)
    solid(12.6, -2.6, 1.2, 3., 1.3, 1.1)
    with fine():
        for x in (-12, -4, 4, 12):
            box(x, 0, 7.4, 2., .3, .1, lamp)
            bar((x, 0, 7.5), (x, 0, 7.8), .03, iron, 4)
    fk.point('door', a+.05, -6.2, .08, 90)
    fk.point('door.2', -a-.05, 2.5, .08, 270)
    fk.point('door.3', -6., 10.7, .08)
    fk.point('door.4', 6., -10.7, .08, 180)
    fk.point('capture', -5.6, 2.1, .08)
    fk.point('work.1', 12.6, -4.2, .08)
    fk.point('work.2', -13.4, 6.8, .08)
    fk.point('stock.1', 8., -7.2, .08, 180)
    fk.point('post.1', -8., -6., 2.9)


def horizontal(x, y, z, profile, c, n=20):
    """A round thing that lies along X: profile (x, radius)."""
    p = lambda i, u, r: (x+u, y+r*math.sin(math.tau*i/n), z+r*math.cos(math.tau*i/n))
    for (u0, r0), (u1, r1) in zip(profile, profile[1:]):
        for i in range(n):
            o = (r0-r1, (u1-u0)*math.sin(math.tau*(i+.5)/n), (u1-u0)*math.cos(math.tau*(i+.5)/n))
            face([q for q in (p(i, u0, r0), p(i+1, u0, r0), p(i+1, u1, r1), p(i, u1, r1))] if r0 > .01 and r1 > .01 else
                 ([p(i, u0, 0), p(i+1, u1, r1), p(i, u1, r1)] if r1 > .01 else [p(i, u0, r0), p(i+1, u0, r0), p(i, u1, 0)]), c, o)


@piece('The great turbine of Spindle on its cradles, 24 m long and 9 m high, scaffolding along it')
def turbine():
    z, y = 4.6, 0
    horizontal(0, y, z, [(12., 3.3), (12.3, 3.9), (12., 4.4), (7., 4.35), (6.6, 4.1)], plate, 28)
    horizontal(0, y, z, [(12., 3.3), (9.8, 3.35)], dark, 28)
    horizontal(0, y, z, [(6.6, 4.1), (1.5, 3.1), (-3., 2.9), (-3.4, 3.2), (-4., 3.2), (-4.3, 2.8), (-8.6, 2.9), (-11.2, 2.0), (-12., 1.7)], hullc, 28)
    horizontal(0, y, z, [(-12., 1.7), (-10.5, 1.5)], dark, 28)
    horizontal(0, y, z, [(13.2, 0), (12.6, .5), (11.4, .9), (10.4, 1.), (10.2, 0)], ochre, 16)
    for i in range(22):                                                                   # the fan
        a0, a1 = math.tau*i/22, math.tau*(i+.62)/22
        r = lambda q, d, u: Vector((u, d*math.sin(q), z+d*math.cos(q)))
        f = [r(a0, .95, 11.2), r(a1, .95, 10.5), r(a1+.1, 3.25, 10.3), r(a0+.1, 3.25, 11.4)]
        face(f, metal, (1, 0, 0)), face([p-Vector((.03, 0, 0)) for p in f], iron, (-1, 0, 0))
    horizontal(0, y, z, [(10., 3.3), (10., .2)], black, 28)
    for u, r in ((5., 3.86), (3.2, 3.5), (0, 3.08), (-1.4, 3.02), (-5.6, 2.92), (-7.4, 2.95)):       # its flanges
        horizontal(0, y, z, [(u-.12, r), (u-.12, r+.22), (u+.12, r+.22), (u+.12, r)], iron, 28)
    with fine():
        for i in range(7):
            q = math.radians(20+20*i)
            u = lambda x_, d: (x_, d*math.sin(q), z+d*math.cos(q))
            fk.pipe([u(4., 3.9), u(.5, 3.4), u(-3., 3.4), u(-6.4, 3.2)], .09, (iron, rusty, ochre)[i % 3], 6)
    for x, w, r in ((8.6, 1.2, 4.3), (.2, 1., 3.), (-7.2, 1., 2.9)):                        # cradles
        for s in sides:
            fk.tier(x, s*2.6, -.6, z-r*.62, w, 1.7, w, 1., ochre, dy=s*.35)
        fk.block(x, 0, -.8, z-r-.05, w, 6., old)
    for x, r, l in ((9.4, 4.3, 5.4), (4., 3.6, 5.2), (-1.5, 2.95, 5.4), (-6.5, 2.85, 4.8), (-10.4, 2.2, 3.)):
        solid(x, 0, z, l, r*1.05, r*1.95), solid(x, 0, z, l, r*1.95, r*1.05), solid(x, 0, z, l, r*1.6, r*1.6)
    # The scaffolding on its back side, a stair at one end, a second way down at the other.
    F = 4.4
    slab(-9.4, -7., 8.6, -5., F, plank, .1, log)
    fk.rail([(-9.3, -5.05), (8.5, -5.05)], F, ochre), fk.rail([(-9.3, -6.95), (8.5, -6.95)], F, ochre)
    for i in range(7):
        for yy in (-6.9, -5.1):
            fk.block(-9.3+2.97*i, yy, -.6, F-.1, .1, .1, iron)
    with fine():
        for i in range(6):
            beam((-9.3+2.97*i, -6.9, .1), (-9.3+2.97*(i+1), -6.9, F-.2), .06, .06, iron)
    k = F/math.tan(math.radians(34))
    stairs(8.6+k, -6., 0, F, 270, metal, w=1.5, hand=ochre, step=tread)
    stairs(-9.4-k, -6., 0, F, 90, metal, w=1.5, hand=ochre, step=tread)
    fk.point('work.1', 6.4, 5.4, 0, 180)
    fk.point('work.2', 2., -6., F, 0)
    fk.point('post.1', -8., -6., F, 180)


@piece('Skips of sorted scrap, 12 m: full cover')
def bins():
    rng = random.Random(41)
    for i, c in enumerate((drab, rusty, ochre)):
        x = -4.2+4.2*i
        for s in sides:
            box(x, s*1.3, 1., 3.9, .12, 2., c, 0, -s*6, bevel=.03)
            box(x+s*1.9, 0, 1., .12, 2.6, 2., c)
            with fine():
                for k in range(4):
                    box(x-1.5+k, s*1.44, 1., .12, .12, 1.8, iron, 0, -s*6)
        box(x, 0, .3, 3.8, 2.5, .3, c)
        solid(x, 0, 1., 3.9, 2.9, 2.)
        for j in range(9):
            w = rng.uniform(.5, 1.5)
            box(x+rng.uniform(-1.3, 1.3), rng.uniform(-.8, .8), 1.7+rng.uniform(-.1, .5), w, rng.uniform(.2, .8), rng.uniform(.1, .5), rng.choice((iron, rusty, burnt, plate)), rng.uniform(0, 180), rng.uniform(-40, 40), rng.uniform(-20, 20))


@piece('Half of a turbine casing, 7 m wide and 3.6 m high: an arch one walks through')
def casing():
    r, t, L, n = 3.4, .34, 2.6, 14
    for i in range(n):
        a0, a1 = -math.pi/2+math.pi*i/n, -math.pi/2+math.pi*(i+1)/n
        p = lambda a, d, y: (d*math.sin(a), y, d*math.cos(a))
        o = (math.sin((a0+a1)/2), 0, math.cos((a0+a1)/2))
        face([p(a0, r+t, -L), p(a1, r+t, -L), p(a1, r+t, L), p(a0, r+t, L)], hullc if i % 5 else rusty, o)
        face([p(a0, r, -L), p(a1, r, -L), p(a1, r, L), p(a0, r, L)], dark, tuple(-v for v in o))
        for y, s in ((-L, -1), (L, 1)):
            face([p(a0, r, y), p(a1, r, y), p(a1, r+t, y), p(a0, r+t, y)], iron, (0, s, 0))
        for y in (-1.6, 0, 1.6):
            face([p(a0, r+t+.16, y-.1), p(a1, r+t+.16, y-.1), p(a1, r+t+.16, y+.1), p(a0, r+t+.16, y+.1)], iron, o)
            for s in sides:
                face([p(a0, r+t, y+s*.1), p(a1, r+t, y+s*.1), p(a1, r+t+.16, y+s*.1), p(a0, r+t+.16, y+s*.1)], iron, (0, s, 0))
    for i in range(7):
        a = -90+180*(i+.5)/7
        q = math.radians(a)
        solid((r+t/2)*math.sin(q), 0, (r+t/2)*math.cos(q), 1.62, 2*L, .4, roll=a)


@piece('Freight house of Spindle beside the highway: a truck bay, stores and a counter under a rusted roof, a lookout on its shoulder')
def freight_house():
    gabled(20, 14, 5.4, 8.4, plate, rustroof, front=[bay(-3.4, shutter=shut), door(7.6, leaf=metal), window(3.2, 2.6)], back=[door(-6, leaf=metal), window(0, 2.6), window(6, 2.6)],
           left=[window(0, 3., sill=2.6, h=1.)], right=[door(3.6, leaf=metal), window(-3, 2.6)])
    # `at` runs right as seen from outside: the bay is at x 3.4 of the front.
    fk.block(-.9, 2.2, .08, 3.6, .22, 8.6, inside)
    fk.block(4.8, -3.6, .08, 3.4, 5.6, .22, inside)
    fk.block(-5.6, -2.6, .08, 3.4, 4.4, .22, inside)
    for x, y, q, n in ((8.8, -.4, 90, 1), (8.8, 3.6, 90, 2), (-2.6, -5.9, 0, 3), (1.2, -5.9, 0, 4)):
        rack(x, y, q, 3.4, n)
    fk.block(-4.8, 2.6, .08, 1.12, .7, 3.8, drab)
    box(-4.8, 2.6, 1.16, .9, 4., .08, plank)
    cabinet(-8.6, -6.1, 0, 1.2, 2.), cabinet(-7.3, -6.1, 0, 1.2, 1.8, c=pale)
    desk(-7.4, 5.6, 180, 2.6, screens=2)
    with fine():
        for x in (-6, 3.4):
            for y in (-3, 3):
                box(x, y, 5.1, 2., .3, .1, lamp)
        letters('SPINDLE FREIGHT', -5.2, 7.05, 4.3, .8, 0, dark)
        for s in sides:
            box(3.4+s*1.5, 1., .1, .24, 10., .03, ochre)
            for i in range(4):
                box(3.4+s*2.95, 7.03, .5+.9*i, .3, .06, .45, ochre if i % 2 else dark)
    # The lookout: a box on legs at the right end, its stair behind.
    T = 5.6
    slab(-14.4, -3., -10.6, 3., T, tread, .16, metal)
    for x in (-14.2, -10.8):
        for y in (-2.8, 2.8):
            fk.block(x, y, -1, T+3., .2, .2, iron)
    for p, q in (((-14.3, 2.9), (-10.7, 2.9)), ((-14.3, -2.9), (-14.3, 2.9))):
        w = abs(p[0]-q[0])+.1, abs(p[1]-q[1])+.1
        fk.block((p[0]+q[0])/2, (p[1]+q[1])/2, T, T+1.1, max(w[0], .1), max(w[1], .1), drab)
    fk.rail([(-10.7, 2.9), (-10.7, -2.9)], T, ochre)
    box(-12.5, 0, T+3.1, 4.8, 7., .12, rustroof, 0, 5, hard=True)
    stairs(-12.4, -3.-T/math.tan(math.radians(34)), 0, T, 0, metal, w=1.5, hand=ochre, step=tread)
    fk.rail([(-13.2, -2.95), (-14.3, -2.95)], T, ochre)
    fk.point('bay', 3.4, 7.05, .08)
    fk.point('door', -7.6, 7.05, .08)
    fk.point('door.2', -6, -7.05, .08, 180)
    fk.point('door.3', -10.05, -3.6, .08, 270)
    fk.point('stock.1', 7.6, 3.6, .08, 90)
    fk.point('stock.2', 7.6, -.4, .08, 90)
    fk.point('work.1', -3.8, 2.6, .08, 270)
    fk.point('work.2', -7.4, 4.4, .08)
    fk.point('post.1', -12.6, 1.8, T)


# ---- Y2, Dust Bowl: the ford under the tanker ----------------------------------------------------------------------------------

@piece('The tanker of Dust Bowl, 26 m: a hull broken open at both ends, a floor and baffles in it, a hatch on its back')
def tanker_hull():
    r, z, n, L = 3.1, 2.7, 20, 10.                                                        # it lies along X, its cab at -X
    p = lambda i, u, d=r: Vector((u, d*math.sin(math.tau*i/n), z+d*math.cos(math.tau*i/n)))
    cols = 12
    for k in range(cols):
        u0, u1 = -L+2*L*k/cols, -L+2*L*(k+1)/cols
        for i in range(n):
            if k in (4, 5) and i in (3, 4, 5, 6):                                         # the hole they cut in its front side
                continue
            if k == cols-1 and i in (17, 18, 19, 0, 1):                                   # torn at the end
                continue
            if k == 8 and i in (19, 0):                                                   # the hatch
                continue
            o = Vector((0, math.sin(math.tau*(i+.5)/n), math.cos(math.tau*(i+.5)/n)))
            c = rusty if (k*7+i*3) % 11 in (0, 4) else hullc
            f = [p(i, u0), p(i+1, u0), p(i+1, u1), p(i, u1)]
            face(f, c, o), face([v-o*.08 for v in f], rusty if (k+i) % 5 == 0 else inside, -o)
    for u in (-L, -5., 0., 5., 9.8):                                                       # its hoops
        for i in range(n):
            if u == 0. and i in (3, 4, 5, 6):
                continue
            a, b, c, d = p(i, u-.1, r+.07), p(i+1, u-.1, r+.07), p(i+1, u+.1, r+.07), p(i, u+.1, r+.07)
            o = Vector((0, math.sin(math.tau*(i+.5)/n), math.cos(math.tau*(i+.5)/n)))
            face([a, b, c, d], iron, o)
            face([a, b, b-o*.1, a-o*.1], iron, (-1, 0, 0)), face([d, c, c-o*.1, d-o*.1], iron, (1, 0, 0))
    # Solids: its sides and its back in three flats, open where the holes are.
    F = .75
    def plate_(u0, u1, deg):
        a = math.radians(deg)
        solid((u0+u1)/2, (r-.05)*math.sin(a), z+(r-.05)*math.cos(a), u1-u0, 2*r*math.sin(math.radians(16.4)), .14, 0, -deg)
    for deg in range(0, 360, 32):
        d = deg
        holes = []
        if 46 < d < 134:
            holes = [(-3.4, .05)]
        if d in (0, 352):
            holes = [(3.3, 5.05), (8.3, L)]
        if d in (32, 320):
            holes = [(8.3, L)]
        u = -L
        for h0, h1 in holes+[(L, L)]:
            if h0-u > .1:
                plate_(u, h0, d)
            u = h1
    solid(0, 0, z-r+.1, 2*L, 2.4, .3)
    w = math.sqrt(r*r-(z-F)**2)-.05                                                         # the floor inside
    slab(-L-.4, -w, L+.4, w, F, grate, .1, metal)
    solid(-3.4/2, w+.2, F-.06, 3.3, .7, .12)
    box(-1.67, w+.35, F-.06, 3.3, .9, .12, plate)
    fk.stairs(-1.67, w+.7+F/math.tan(math.radians(34)), 0, F, 180, metal, w=2., step=tread)
    for q, y in ((1, 0), (-1, -.4)):                                                       # a plate up to each end
        box(q*(L+1.95), y, F/2-.1, 3.3, 2.2, .1, plate, roll=q*13.2, hard=True)
    for u, side in ((-5., 1), (2.2, -1)):                                                  # baffles, open at one side
        y0, y1 = (-w, .7) if side > 0 else (-.7, w)
        box(u, (y0+y1)/2, F+1.15, .1, y1-y0, 2.3, metal, hard=True)
        box(u, 0, F+3.2, .1, 4., 1.2, metal)
    # Over the back: a walk, the hatch, a stair up outside and a steep one down inside.
    T = z+r+.12
    slab(-8., -.8, 3.3, .8, T, tread, .1, metal), slab(5.05, -.8, 8., .8, T, tread, .1, metal)
    for s in sides:
        slab(3.3, min(s*.62, s*.8), 5.05, max(s*.62, s*.8), T, tread, .1, metal)
        fk.rail([(-8. if s > 0 else -6.4, s*.8), (8., s*.8)], T, ochre)
    slab(-8., -4.6, -6.4, -.8, T, tread, .1, metal)
    stairs(-6.4+T/math.tan(math.radians(34)), -4., 0, T, 270, metal, w=1.3, hand=ochre, step=tread)
    fk.rail([(-6.4, -.8), (-6.4, -3.3)], T, ochre), fk.rail([(-8., -.8), (-8., -4.6), (-6.4, -4.6)], T, ochre)
    for x in (-7.9, -6.5):
        fk.block(x, -4.5, -.6, T-.1, .12, .12, iron)
    # inside: a pile of tanks one climbs down by from the hatch
    for x, h in ((5.4, 1.5), (6.5, 1.05), (7.5, .6)):
        fk.block(x, 0, F, F+h, 1.1, 1.5, (drab, olive, pale)[int(h*2) % 3], bevel=.04)
    fk.block(4.4, 0, F, F+1.95, 1.1, 1.3, ochre, bevel=.04)
    # The cab, torn off and turned.
    fk.tier(-15.6, 1.4, .3, 2.1, 2.6, 2.6, 2.5, 2.5, plate, turn=24, bevel=.05)
    fk.tier(-15.6, 1.4, 2.1, 3.2, 2.5, 2.4, 1.8, 2.2, rusty, turn=24, bevel=.05)
    for s in sides:
        wheel((-15.+s*.4, 1.4+s*1.3, .5), (math.sin(math.radians(24)), math.cos(math.radians(24)), 0), .62, .46)
        wheel((8.6, s*2.6, .3), (0, 1, .2), .62, .5), wheel((6.9, s*2.6, .3), (0, 1, .2), .62, .5)
    rng = random.Random(51)
    for i in range(12):
        s = rng.uniform(.5, 1.4)
        rock(rng.uniform(-11, 11), rng.choice((-3.4, 3.6))+rng.uniform(-.4, .5), -.2, s, s*.8, s*.6, rng.uniform(0, 180), 0, 0, 510+i, redrock, hard=False, n=5)
    # What the wreckers brought: an awning at the hole, a bench, lamps; a table and the radio inside.
    drape([[(-4., 2.9, 4.4), (.6, 2.9, 4.4)], [(-4.1, 4.6, 3.6), (.7, 4.6, 3.6)], [(-4.2, 6.2, 2.9), (.8, 6.2, 2.9)]], canvas)
    for x in (-4.1, .7):
        bar((x, 6.1, 0), (x, 6.1, 2.95), .05, log)
        solid(x, 6.1, 1.4, .12, .12, 2.8)
    fk.block(-1.6, -1.75, F, F+.9, 2.6, .8, dark)
    with fine():
        box(-1.2, -1.8, F+1.15, .7, .3, .4, drab), box(-2.2, -1.8, F+1.05, .5, .3, .24, olive)
        for x in (-7.4, -1.6, 4.):
            box(x, 0, z+r-.3, 1.4, .2, .08, lamp)
    fk.point('door', -1.67, w+.8, F)
    fk.point('door.2', L+.3, 0, F, 90)
    fk.point('door.3', -L-.3, 0, F, 270)
    fk.point('capture', -1.6, -.4, F)
    fk.point('work.1', .9, 4.6, 0, 270)
    fk.point('post.1', -3., 0, T)
    fk.point('roof', 2.6, 0, T)


salt = paint('Salt crust', '9c7f6a', .92)
salt2 = paint('Salt crust, dusty', '8f6d58', .95)
salt3 = paint('Salt crust, red dust over it', '7f5a47', .97)


@piece('A stretch of salt pan, 20 by 16 m: a dull crust in plates of every size, thin and torn at the edge, gone into the dust there')
def salt_pan():
    rng = random.Random(97)
    lobes = [rng.uniform(.62, 1.) for _ in range(11)]
    def rim(a):                                                                            # how far it goes that way: tongues and bays
        u = (a/math.tau % 1)*11
        i, f = int(u), u-int(u)
        f = f*f*(3-2*f)
        return lobes[i % 11]*(1-f)+lobes[(i+1) % 11]*f
    pts = []
    for _ in range(9000):
        x, y = rng.uniform(-10.4, 10.4), rng.uniform(-8.4, 8.4)
        r = math.hypot(x/10.4, y/8.4)/rim(math.atan2(y, x))
        if r < 1.25 and all(math.hypot(x-p[0], y-p[1]) > (.5+.62*p[3])*(1.15-.35*min(1, r)) for p in pts):
            pts.append((x, y, r, rng.random()))
    for x, y, r, u in pts:
        if r > .55 and rng.random() < (r-.55)*1.9 or r > 1.02:
            continue
        cell = [Vector((x+2*math.cos(math.tau*i/12), y+2*math.sin(math.tau*i/12), 0)) for i in range(12)]
        for q in pts:                                                                      # what is nearer to it than to the others
            d = Vector((q[0]-x, q[1]-y, 0))
            if 0 < d.length < 4:
                m, nn, out = Vector((x, y, 0))+d/2, d.normalized(), []
                for a, b in zip(cell, cell[1:]+cell[:1]):
                    da, db = (a-m).dot(nn), (b-m).dot(nn)
                    if da <= 0:
                        out.append(a)
                    if da*db < 0:
                        out.append(a+(b-a)*(da/(da-db)))
                cell = out
        if len(cell) < 3:
            continue
        o, k = Vector((x, y, 0)), .97-.3*max(0, r-.35)
        t = r+rng.uniform(-.22, .22)
        c, h = (salt if t < .5 else salt2 if t < .82 else salt3), max(.012, .05-.045*r+rng.uniform(0, .02))
        edge = [o+(p-o)*k*rng.uniform(.93, 1.) for p in cell]
        face([(p.x, p.y, h) for p in edge], c, (0, 0, 1))
        for p, q in zip(edge, edge[1:]+edge[:1]):
            e, g = p+(p-o)*.14, q+(q-o)*.14
            face([(p.x, p.y, h), (q.x, q.y, h), (g.x, g.y, -.06), (e.x, e.y, -.06)], salt3, (p+q)/2-o)
    solid(0, 0, 0, 13, 10, .05)


@piece('Flood gauge of Dust Bowl: a striped pylon 17 m high on a drum of concrete, a gallery round it with the keeper\'s hut')
def flood_gauge():
    r, T = 4.4, 6.4
    lathe(0, 0, [(2.9, -5.), (2.7, 0), (2.4, T-.6), (r, T-.2)], concrete, 16, smooth=False)
    fk.disc_solid(0, 0, 2.6, -5., T-.4, 8)
    prism(ring(16, r), T-.2, T, deckc)
    fk.disc_solid(0, 0, r, T-.2, T, 12)
    pts = [(p.x, p.y) for p in (fk._turned(a) @ Vector((0, r-.12, 0)) for a in range(62, 379, 31))]
    fk.rail(pts, T, ochre)
    for i in range(9):                                                                     # the bands, one to a metre
        lathe(0, 0, [(2.72-.055*i, .15+.68*i), (2.70-.055*i, .15+.68*i+.34)], red if i % 2 else white, 16, smooth=False)
    # The stair along two sides, then on to the gallery at the back.
    k = T/2/math.tan(math.radians(34))
    stairs(3.6, -.2-r+2*k-.6, 0, T/2, 180, metal, w=1.4, hand=ochre, step=tread)
    y = -.2-r+k-.6
    slab(2.85, y-1.7, 5.8, y, T/2, tread, .14, metal)
    stairs(5.05, y, T/2, T, 0, metal, w=1.4, hand=ochre, step=tread)
    slab(2.6, y+k, 5.8, y+k+1.5, T, tread, .14, metal), slab(1.9, 2.4, 4., y+k, T+.01, tread, .14, metal)
    fk.rail([(5.75, y+k), (5.75, y+k+1.45), (2.65, y+k+1.45), (2.65, 4.5), (1.6, 4.05)], T, ochre)
    fk.rail([(2.9, y), (2.9, y-1.65), (5.75, y-1.65), (5.75, y)], T/2, ochre)
    for x, yy, h in ((2.95, y-1.6, T/2), (5.7, y-1.6, T/2), (5.7, y+k+1.4, T), (5.7, y+k+.1, T)):
        fk.block(x, yy, -2., h-.14, .14, .14, iron)
    fk.room(-1.2, 0, 4.2, 3.6, T, 2.7, adobe, inside, east=[door(0, leaf=metal)], north=[window(0, 2.2)], south=[window(0, 2.2)], west=[window(0, 1.8)], t=.2)
    slab(-3.7, -2.3, 1.3, 2.3, T+2.9, rustroof, .16, inside)
    desk(-2.6, 0, 90, 2., T, 1)
    fk.block(-1.2, 0, T+2.9, T+10.5, .7, .7, concrete)
    for i in range(7):
        box(-1.2, 0, T+3.5+1.0*i, .78, .78, .5, red if i % 2 else white)
    for z, l in ((T+9.6, 1.6), (T+8.4, 1.1)):
        box(-1.2, 0, z, 2*l, .08, .08, iron)
    lathe(-1.2, 0, [(.3, T+10.5), (.3, T+10.9), (0, T+11.)], amber, 8)
    dish(-1.2, .5, T+7.2, .7, 10)
    fk.point('post.1', 2.4, 1.6, T, 60)
    fk.point('work.1', -1.4, 0, T, 270)


@piece('Ford store of Dust Bowl: thick walls of mud plaster half under the sand, a truck bay, a flat roof with a wall to the chest')
def ford_store():
    a, b, T = 8., 6.4, 5.4
    fk.footing(-a, -b, a, b, old, yard, lip=.2)
    fk.room(0, 0, 2*a, 2*b, 0, T, adobe, inside, north=[bay(-3.6, shutter=rustroof), door(4.6, leaf=plank), window(1.8, 1., 2.2, .7)], south=[door(5, leaf=plank), window(-1, 1., 2.2, .7), window(-5, 1., 2.2, .7)],
            east=[window(-2, 1., 2.2, .7), window(2, 1., 2.2, .7)], west=[window(2, 1., 2.2, .7)], t=.6)
    # `at` runs right as seen from outside: the bay is at x 3.6 of the front.
    slab(-a, -b, a, b, T+.3, old, .3, inside)
    fk.parapet(-a, -b, a, b, T+.3, adobe, cap=sandcap, gaps=[('w', -5.9, -4.2)])
    for s in sides:                                                                        # buttresses, and sand against the sides
        for y in (-5.6, 0, 5.6):
            fk.tier(s*(a+.3), y, -1, T-.6, 1.3, 1.1, .5, .8, adobe, dx=-s*.3)
    with fine():
        for i in range(6):
            box(-6.5+2.6*i, b+.35, T-.3, .2, 1., .2, log)
    for i, (x, y, w, d, h) in enumerate(((9.6, -2.6, 5., 8., 1.7), (10., 3., 4., 5., 1.1), (0, -8., 5., 4., 1.))):
        rock(x, y, -.5, w, d, h, 0, 0, 0, 610+i, bank, hard=False, n=10)
        solid(x, y, h*.28, w*.7, d*.7, h*.7)
    k = (T+.3)/math.tan(math.radians(34))
    stairs(-a-1.1, -4.2+k, 0, T+.3, 180, metal, w=1.4, hand=ochre, step=tread)
    slab(-a-1.9, -6., -a+.1, -4.2, T+.3, tread, .16, metal)
    fk.rail([(-a-1.85, -4.2), (-a-1.85, -5.95), (-a, -5.95)], T+.3, ochre)
    fk.block(-a-1.75, -5.85, -1, T+.14, .16, .16, iron)
    fk.block(.4, 2., .08, 3.6, .24, 8.2, inside)
    fk.block(-2.6, -3.4, .08, 3.6, .24, 5.4, inside)
    rack(6.9, -2., 90, 3.2, 1), rack(2., -5.4, 0, 3., 2), rack(-7., 2.6, 90, 2.8, 3)
    fk.block(-3.2, 1.2, .08, 1.12, 3.2, .7, drab)
    box(-3.2, 1.2, 1.16, 3.4, .9, .08, plank)
    lathe(-6.4, -4.8, [(.7, .08), (.74, 1.4), (.5, 1.7), (.3, 1.75), (0, 1.75)], adobe, 14)
    solid(-6.4, -4.8, .85, 1.3, 1.3, 1.6)
    with fine():
        box(-4., 1.2, 1.36, .4, .1, .34, screen)
        for x, y in ((3.6, 0), (-4., 3.6), (3.6, 4.4), (-5., -3)):
            box(x, y, T-.1, 1.6, .3, .1, lamp)
        letters('FORD', 3.6, b+.02, T-.2, .6, 0, dark)
    fk.point('bay', 3.6, b+.05, .08)
    fk.point('door', -4.6, b+.05, .08)
    fk.point('door.2', 5, -b-.05, .08, 180)
    fk.point('stock.1', 5.6, -2., .08, 90)
    fk.point('stock.2', 2., -4.2, .08, 180)
    fk.point('work.1', -3.2, 2.4, .08, 180)
    fk.point('post.1', 0, 5., T+.3)
    fk.point('roof', 2, 0, T+.3)


@piece('A great culvert pipe broken out of the road, 12 m long and 3.4 m wide: one walks through it')
def pipe_broken():
    r, t, n = 1.75, .3, 14
    rng = random.Random(71)
    p = lambda i, y, d: (d*math.sin(math.tau*i/n), y, 1.25+d*math.cos(math.tau*i/n))
    ends = [(-6+rng.uniform(0, 1.4), 6-rng.uniform(0, 1.8)) for _ in range(n)]
    for i in range(n):
        y0, y1 = ends[i]
        o = (math.sin(math.tau*(i+.5)/n), 0, math.cos(math.tau*(i+.5)/n))
        if i in (0, 1):                                                                    # its crown fell in the middle
            parts = ((y0, -1.4), (1.2, y1))
        else:
            parts = ((y0, y1),)
        for a, b in parts:
            face([p(i, a, r+t), p(i+1, a, r+t), p(i+1, b, r+t), p(i, b, r+t)], concrete, o)
            face([p(i, a, r), p(i+1, a, r), p(i+1, b, r), p(i, b, r)], old, tuple(-v for v in o))
            for y, s in ((a, -1), (b, 1)):
                face([p(i, y, r), p(i+1, y, r), p(i+1, y, r+t), p(i, y, r+t)], old, (0, s, 0))
            for u, q in ((i, -1), (i+1, 1)):
                face([p(u, a, r), p(u, b, r), p(u, b, r+t), p(u, a, r+t)], old, (q*math.cos(math.tau*u/n), 0, -q*math.sin(math.tau*u/n)))
    for deg in range(0, 360, 45):
        a = math.radians(deg)
        w = 2*(r+t)*math.tan(math.radians(22.5))
        for y0, y1 in (((-5.2, -1.4), (1.2, 5.)) if deg in (0, 45) else ((-5.4, 5.2),)):
            solid((r+t/2)*math.sin(a), (y0+y1)/2, 1.25+(r+t/2)*math.cos(a), w, y1-y0, t, roll=deg)
    fk.slab(-1.2, -5.6, 1.2, 5.4, -.28, bank, .3, bank)
    for i, (x, y, q) in enumerate(((2.8, -1, 12), (-3.2, 3.4, 40), (3.2, 4.6, 70), (-2.9, -4.2, 20))):
        box(x, y, .3, 1.8, 1.2, .5, concrete, q, 14, -8, bevel=.05, hard=True)
        with fine():
            for k in range(4):
                bar((x-.5+.3*k, y, .5), (x-.6+.35*k, y+.3, 1.2+.1*k), .02, rusty, 4)


if __name__ == '__main__':
    common.build(PIECES)
