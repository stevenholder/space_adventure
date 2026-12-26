# Part of frontier_assembly.py: Silt Yard, Root Bend, Moss and Lichen (#546): what only they have.

silt = fk.paint('Wet silt', '6d5c47', .55)
hullred = fk.paint('Hull red', '8f4231', tex='plate')
citrus = fk.paint('Citrus', 'f2ab22', .55, light=.08)
granite_ = fk.paint('Granite', 'b4b6b6', tex='granite', span=5)
lichen = fk.paint('Lichen', 'd8c24a', tex='granite', span=2.5)
netting = fk.paint('Green netting', '5f7a48', .9, tex='cloth')
oldbark = fk.paint('Old bark', '8d7a66', tex='bark')


def fruit(x, y, z, r, c=citrus):
    lathe(x, y, [(.0, z-r), (r*.75, z-r*.68), (r, z), (r*.75, z+r*.68), (.0, z+r)], c, 7)


def heap(x, y, z, w, d, n=14, r=.13):
    """Fruit in a box: a bed of it, and some that lie on top."""
    rows = [[(x-w/2+w*i/4, y-d/2+d*j/3, z+rng.uniform(-.03, .05)) for i in range(5)] for j in range(4)]
    loft(rows, citrus, closed=False)
    for i in range(n):
        fruit(x+rng.uniform(-.42, .42)*w, y+rng.uniform(-.42, .42)*d, z+.05, r)


def barge_(at_, l=22., w=6., h=2.6, cargo=True):
    """A river barge along its own Y with the bow at +Y; at_(a, b, c) says where a place of it lies."""
    secs = ((-l/2, .40, .47, .9, h), (-l/2+2.2, .44, .5, 0, h), (l/2-6, .44, .5, 0, h), (l/2-2.4, .36, .46, .5, h+.25), (l/2-.6, .14, .28, 1.4, h+.6), (l/2, .02, .06, 2.0, h+.75))
    low = [[at_(k*q*w, b, z) for k, q, z in ((-1, (u*.4+v*.6), lo+(hi-lo)*.55), (-1, u, lo+.25), (-.8, u, lo), (.8, u, lo), (1, u, lo+.25), (1, (u*.4+v*.6), lo+(hi-lo)*.55))] for b, u, v, lo, hi in secs]
    loft(low, hullred, closed=False)
    for k in sides:
        up = [[at_(k*(u*.4+v*.6)*w, b, lo+(hi-lo)*.55), at_(k*v*w, b, hi), at_(k*v*w, b, hi+.12), at_(k*(v*w-.25), b, hi+.12)] for b, u, v, lo, hi in secs]
        loft([list(q) for q in zip(*up)], [jade, ochre, ochre], closed=False, flip=k > 0, smooth=False)
    face(low[0]+[at_(k*.47*w, -l/2, h) for k in (1, -1)], jade, at_(0, -l, 0)-at_(0, 0, 0))
    decks = [[at_(-v*w, b, hi) for b, u, v, lo, hi in secs], [at_(v*w, b, hi) for b, u, v, lo, hi in secs]]
    loft([[a, b] for a, b in zip(*decks)], plank, closed=False, smooth=False)


def ground(a, b, c):
    return Vector((a, b, c))


# ---- Silt Yard ----------------------------------------------------------------------------------------

@piece('Slipway: 56 m of timber deck that rises from the water to a winch house, a barge on its cradle halfway', 16000)
def slipway():
    lo, hi, half, w = -1.8, 5.0, 28., 11.
    tilt = math.atan2(hi-lo, 2*half)
    Z = lambda y: lo+(hi-lo)*(y+half)/(2*half)
    n = 70
    for i in range(n):                                      # sleepers, some of them old, some new
        y = -half+2*half*(i+.5)/n
        box(rng.uniform(-.12, .12), y, Z(y)-.07, w+rng.uniform(-.2, .3), .7, .14, (plank, wood, plank)[i % 3], 0, math.degrees(tilt))
    m = -.3
    solid(0, 0, (lo+hi)/2+m/2-.02, w, 2*half/math.cos(tilt), .3, 0, math.degrees(tilt))
    for x in (-4.6, -.4, 3.8):
        bar((x, -half, lo-.35), (x, half, hi-.35), .24, plank, 5)
    for y in range(-18, 28, 6):
        z = Z(y)
        for x in (-4.6, -.4, 3.8):
            lathe(x, y, [(.24, -2), (.22, z-.4)], bark, 7)
            if z > 1.2:
                solid(x, y, (z-.5)/2, .5, .5, z-.5)
        if z > 1.8:
            for a, b in ((-4.6, -.4), (3.8, -.4)):
                bar((a, y, .1), (b, y, z-.5), .1, plank, 4)
    for x in (.6, 5.0):                                     # the rails the cradle runs on
        bar((x, -half, lo+.12), (x, half-5, Z(half-5)+.12), .09, rust, 4)
    with fine():
        bar((2.8, 13, Z(13)+.25), (2.8, half-4, Z(half-4)+.9), .045, frame, 4)
    y0 = -1.0
    c, s = math.cos(tilt), math.sin(tilt)
    z0 = Z(y0)+.75
    def on(a, b, h):
        return Vector((2.8+a, y0+b*c-h*s, z0+b*s+h*c))
    barge_(on, 22, 5.0, 2.5)
    p = on(0, -1, 1.2)
    solid(*p, 4.8, 19, 2.6, 0, math.degrees(tilt))
    p = on(0, 9.4, 1.9)
    solid(*p, 2.8, 2.6, 1.8, 0, math.degrees(tilt))
    for b in (-8, -3, 2, 7):                                # the cradle
        p = on(0, b, -.35)
        box(*p, 5.4, .5, .5, rust, 0, math.degrees(tilt))
        for k in sides:
            q = on(k*2.6, b, .4)
            box(*q, .3, .4, 1.6, rust, 0, math.degrees(tilt))
    s_ = [on(a, b, 2.55) for a, b in ((-1.4, -7), (1.4, -7), (1.4, -3), (-1.4, -3))]
    top = [p+Vector((0, 0, 1.9)) for p in s_]
    for i in range(4):
        j = (i+1) % 4
        face([s_[i], s_[j], top[j], top[i]], shell, (s_[i]+s_[j])/2-sum(s_, Vector())/4)
    face(top, jade, (0, 0, 1))
    solid(*(sum(s_, Vector())/4+Vector((0, 0, .9))), 2.8, 4, 1.9)
    with fine():
        for i in range(4):                                  # plates that are off: she is being mended
            p = on(-2.5, -5+3.2*i, 1.55)
            box(*p, .06, 1.6, .9, (frame, metal, rust, frame)[i], 0, math.degrees(tilt))
        for b in (-6, 0, 6):
            q = on(-2.9, b, 0)
            bar(tuple(q), tuple(q+Vector((0, 0, 3.0))), .05, wood, 5)
        a, b = on(-2.9, -6.4, 1.9), on(-2.9, 6.4, 1.9)
        bar(tuple(a), tuple(b), .05, wood, 5)
    # The head: a deck with the winch under a white scale.
    y1 = half
    box(0, y1+3.0, hi-.12, w+1, 6.2, .24, plank, hard=True)
    for x in (-5.2, 0, 5.2):
        for y in (y1+.6, y1+5.6):
            lathe(x, y, [(.3, -1.5), (.26, hi-.2)], bark, 8)
            solid(x, y, hi/2-.2, .55, .55, hi-.4)
    for k in sides:
        rail([(k*5.9, y1), (k*5.9, y1+6.0)], hi, ochre)
        rail([tuple((k*5.35, y, Z(y))) for y in (6, y1)], 0, ochre) if k < 0 else rail([(k*5.35, 14, Z(14)), (k*5.35, y1, hi)], 0, ochre)
    rail([(5.9, y1+6.0), (-3.0, y1+6.0)], hi, ochre)
    s = Set(2.8, y1+2.4, hi, 0)
    lathe_y(2.8, y1+2.4, hi+1.2, .75, 1.7, rust, frame)
    s.box(0, 0, .3, 2.6, 2.4, .5, metal, .05)
    for k in sides:
        s.box(k*1.2, 0, 1.0, .2, 1.4, 1.7, jade, .05)
    s.solid(0, 0, 0, 2.0, 2.8, 2.4)
    console(-.4, y1+3.6, hi, 180, 1.4)
    pts = [Vector((2.8, y, z)) for y, z in ((y1+6.6, hi+1.8), (y1+6.2, hi+3.2), (y1+4.4, hi+4.4), (y1+1.6, hi+5.0), (y1-1.6, hi+5.4), (y1-3.2, hi+6.2))]
    blade(pts, (1, 0, 0), [3.4, 5.4, 6.6, 6.4, 4.4, .5], thick=.25, droop=.1)
    for x in (.2, 5.4):
        block(x, y1+5.2, hi, hi+3.4, .26, .26, jade)
    run = hi/math.tan(math.radians(SLOPE))
    stairs(-4.6, y1+5.9+run, 0, hi, 180, metal, 1.7, ochre, 'lr')
    cases(-4.6, y1+1.6, hi, 10, high=1.1)
    spot('post.0', -3.0, y1+4.4, hi+.02, 180)
    spot('work.0', -.4, y1+2.7, hi+.02, 0)


@piece('Grab crane: a glazed cab on a white drum, a jade jib of 27 m over the slip and its grab full of silt', 30000)
def siltcrane():
    lathe(0, 0, [(6.2, -1.2), (6.2, .5), (5.6, .8), (3.4, .9)], stone, 28)
    fk.disc_solid(0, 0, 6.0, -1, .8, 10)
    with fine():
        lathe(0, 0, [(5.3, .8), (5.3, 1.0), (5.0, 1.0)], rust, 32)
    lathe(0, 0, [(3.2, .8), (2.6, 1.6), (2.2, 5.0), (2.5, 7.2), (3.3, 8.0)], shell, 24)
    for z in (2.6, 4.4):
        lathe(0, 0, [(2.52-.05*z, z-.14), (2.62-.05*z, z), (2.52-.05*z, z+.14)], jade, 24)
    fk.disc_solid(0, 0, 2.5, .8, 8, 8)
    # A walk round the drum, for the greaser and for a lookout.
    z = 5.6
    ring = round_(0, 0, 4.7, 24, math.pi/24)
    floor(ring, z, .26, deck, metal, jade, holes=[(0, 0, 3.4, 3.4)])
    for i in range(8):
        d = dir_(45*i+10)
        bar((d.x*2.2, d.y*2.2, z-1.5), (d.x*4.4, d.y*4.4, z-.2), .1, jade, 5)
    st = 230
    d = dir_(st)
    run = z/math.tan(math.radians(SLOPE))
    f = d*(4.6+run)
    stairs(f.x, f.y, 0, z, st+180, metal, 1.7, ochre, 'lr')
    L = length(ring)
    e = nearest(ring, *(d*4.7).xy)
    rail([at(ring, (e+1.1+(L-2.2)*i/16) % L) for i in range(17)], z, ochre, every=2.4)
    # What turns: the ring, the cab, the machine house with its weight, the jib.
    lathe(0, 0, [(3.4, 8.0), (3.5, 8.2), (3.5, 8.6), (3.2, 8.8)], frame, 28)
    box(0, -3.4, 10.0, 5.2, 5.4, 2.6, jade, bevel=.25)
    solid(0, -3.4, 10.0, 5.2, 5.4, 2.6)
    box(0, -6.8, 9.8, 5.6, 1.8, 3.0, stone, bevel=.15)
    solid(0, -6.8, 9.8, 5.6, 1.8, 3)
    letters('SILT YARD', 2.62, -3.4, 10.2, .95, 90, shell)
    letters('SILT YARD', -2.62, -3.4, 10.2, .95, 270, shell)
    lathe(0, .6, [(3.0, 8.8), (3.3, 9.6)], shell, 16)
    spin(0, .6, [(3.3, 9.6), (3.6, 11.2), (3.4, 12.4)], glass, 16)
    lathe(0, .6, [(3.9, 12.3), (3.95, 12.6), (2.8, 13.4), (1.0, 13.9), (.05, 14.0)], jade, 16)
    fk.disc_solid(0, .6, 3.4, 8.8, 13.4, 8)
    for i in range(8):
        d = dir_(45*i+22.5)
        bar((d.x*3.3, .6+d.y*3.3, 9.6), (d.x*3.42, .6+d.y*3.42, 12.4), .09, jade, 5)
    with fine():
        lathe(0, .6, [(.05, 12.0), (.7, 12.1), (.05, 12.25)], warm, 10)
        box(0, 1.4, 10.0, 1.4, .8, .9, frame)
        box(0, 1.7, 10.6, 1.2, .1, .5, screen)
    A, B = Vector((0, 3.2, 10.0)), Vector((0, 27.0, 21.0))
    v = (B-A).normalized()
    up = Vector((1, 0, 0)).cross(v)
    if up.z < 0:
        up = -up
    N = 11
    def chord(i, k, q):
        t = i/N
        wide = .95+.55*math.sin(math.pi*min(1, t*1.1+.12))-.5*t
        return A+(B-A)*t+Vector((k*wide*.75, 0, 0))+up*(q*wide*.85)
    for k in sides:
        for q in sides:
            sk.tube([chord(i, k, q) for i in range(N+1)], .16, jade, 6, smooth=True)
        with fine():
            for i in range(N):
                bar(tuple(chord(i, k, -1)), tuple(chord(i+1, k, 1)), .07, jade, 4)
                bar(tuple(chord(i, k, 1)), tuple(chord(i, k, -1)), .06, jade, 4)
    with fine():
        for i in range(N):
            for q in sides:
                bar(tuple(chord(i, -1, q)), tuple(chord(i+1, 1, q)), .06, jade, 4)
    for i in range(0, N, 2):
        beam(A+(B-A)*i/N, A+(B-A)*min(1, (i+2)/N), 1.9, 2.0)
    top = Vector((0, -3.2, 17.4))
    for k in sides:
        bar((k*2.0, -1.0, 11.2), (k*.4, top.y, top.z), .17, jade, 6)
        bar((k*2.0, -5.6, 11.2), (k*.4, top.y, top.z), .14, jade, 6)
        with fine():
            for i in (7, 11):
                bar((k*.4, top.y, top.z), tuple(chord(i, k*.8, 1)), .04, frame, 4)
    solid(0, -3.2, 14.2, 3, 3, 5.6)
    lathe_y(0, B.y+.1, B.z+.1, .75, .5, metal, frame)
    g = Vector((0, B.y+.5, 9.2))
    with fine():
        for k in sides:
            bar((k*.25, B.y+.7, B.z), (k*.35, g.y, g.z+1.4), .035, frame, 4)
        for k in sides:                                     # the grab: two shells that close
            rows = [[(x, g.y+k*yy, g.z+zz) for x in (-1.1, 1.1)] for yy, zz in ((.05, 1.2), (.75, .95), (1.25, .2), (1.1, -.6), (.1, -1.15))]
            loft(rows, rust, closed=False, flip=k > 0)
            loft(rows, frame, closed=False, flip=k < 0)
            for x in sides:
                face([rows[i][0 if x < 0 else 1] for i in range(5)], rust, (x, 0, 0))
        box(0, g.y, g.z+1.35, 1.6, .5, .4, ochre)
        lathe(0, g.y, [(1.15, g.z+.6), (.8, g.z+.95), (.05, g.z+1.1)], silt, 9)
    solid(0, g.y, g.z+.1, 2.2, 2.4, 2.6)
    for k in sides:
        box(k*1.4, 6.2, 9.4, .5, .5, .4, warm)
    spot('post.0', 0, -3.5, z+.02, 180)
    spot('work.0', dir_(70).x*7.4, dir_(70).y*7.4, 0, 250)


@piece('Barge hall: a hull of 50 m that lies keel up on posts for a roof, a barge on stocks under it, two truck bays, a gallery', 30000)
def bargehall():
    W, D = 42., 24.
    floor(rect(0, 0, W, D), FLOOR, 1.6, slate, None, stone)
    secs = ((-26, 1.0, 12.4, 15.4), (-23.4, 5.4, 9.0, 14.6), (-18, 10.2, 6.6, 13.4), (-9, 12.7, 6.0, 12.8), (0, 13.1, 6.0, 12.7), (9, 12.7, 6.0, 12.8), (18, 10.2, 6.6, 13.4), (23.4, 5.4, 9.0, 14.6), (26, 1.0, 12.4, 15.4))
    def cut(x, q, lo, hi, d=0.):
        return [(x, k*(q*c+d*.6), lo+(hi-lo)*z+d) for k, c, z in ((-1, 1, 0), (-1, .97, .28), (-1, .8, .6), (-1, .46, .86), (-1, .1, 1), (1, .1, 1), (1, .46, .86), (1, .8, .6), (1, .97, .28), (1, 1, 0))]
    outer, inner = [cut(*s, .28) for s in secs], [cut(*s) for s in secs]
    loft(outer, plank, closed=False, flip=True, over=True)
    loft(inner, shell, closed=False, over=True)
    for k in (0, 9):
        loft([[a[k], b[k]] for a, b in zip(outer, inner)], jade, closed=False, flip=k == 9)
    for s, o in ((0, -1), (-1, 1)):
        face(outer[s], jade, (o, 0, 0))
    for a, b in zip(inner, inner[1:]):
        for i in range(9):
            p = [Vector(q) for q in (a[i], a[i+1], b[i+1], b[i])]
            m = sum(p, Vector())/4
            y0, z0 = (p[0].y+p[3].y)/2, (p[0].z+p[3].z)/2
            y1, z1 = (p[1].y+p[2].y)/2, (p[1].z+p[2].z)/2
            solid(m.x, m.y, m.z+.14, abs(b[0][0]-a[0][0])+.05, math.hypot(y1-y0, z1-z0)+.05, .3, 0, math.degrees(math.atan2(z1-z0, y1-y0)))
    # The keel on top, and strakes of jade along the sides.
    sk.tube([Vector((s[0], 0, s[3]+.45)) for s in secs], .42, jade, 6, smooth=True)
    for k in sides:
        sk.tube([Vector((s[0], k*(s[1]*.97+.3), s[2]+(s[3]-s[2])*.3+.28)) for s in secs], .13, jade, 5, smooth=True)
    with fine():                                            # ribs inside
        for x in range(-18, 19, 4):
            i = min(range(len(secs)-1), key=lambda j: abs((secs[j][0]+secs[j+1][0])/2-x))
            t = (x-secs[i][0])/(secs[i+1][0]-secs[i][0])
            sec = [a+(b-a)*t for a, b in zip(secs[i], secs[i+1])]
            pts = [Vector(p)-Vector((0, 0, .12)) for p in cut(*sec)]
            sk.tube(pts, .16, wood, 4)
    # Posts, splayed like the shores of a ship.
    for x in (-18, -9, 0, 9, 18):
        for k in sides:
            y = 11.2 if abs(x) < 18 else 9.4
            top = Vector((x, k*y, 6.4 if abs(x) < 18 else 7.0))
            block(x, k*11.2, -.6, .7, .9, .9, stone)
            bar((x, k*11.2, .5), tuple(top), .24, jade, 8)
            solid(x, k*11.2, 3.2, .5, .5, 6.2)
            with fine():
                for u in sides:
                    if abs(x+u*2.4) < 20:
                        bar((x, k*(11.2+y)/2, 4.4), (x+u*2.4, k*(y-.2), 6.4), .1, jade, 5)
    # The barge on its stocks along the hall, her deck a storey up.
    zd = 3.6
    def lie(a, b, c_):
        return Vector((b, -a-1.4, c_+1.0))
    barge_(lie, 27, 6.4, 2.6)
    solid(-1.4, -1.4, 2.3, 23, 6.3, 2.6)
    solid(11.4, -1.4, 2.9, 3.2, 3.4, 2.1)
    for x in (-10, -5, 0, 5, 9):
        box(x, -1.4, .6, .7, 4.8, .9, plank)
        for k in sides:
            with fine():
                bar((x, -1.4+k*4.6, .1), (x, -1.4+k*3.0, 2.4), .11, wood, 5)
    box(-9.4, -1.4, zd+1.1, 4.4, 3.8, 2.2, shell, bevel=.12)
    solid(-9.4, -1.4, zd+1.1, 4.4, 3.8, 2.2)
    box(-9.4, -1.4, zd+2.3, 5.0, 4.4, .18, jade, bevel=.05)
    with fine():
        box(-7.17, -1.4, zd+1.45, .06, 2.8, .8, glass)
        box(-9.4, .52, zd+1.45, 2.8, .06, .8, glass)
        for i in range(3):
            box(-2+3.2*i, 1.72, 2.1, 1.8, .08, 1.0, (frame, metal, rust)[i])
    cases(2.4, -2.8, zd, 5, high=1.1)
    cases(-3.6, .2, zd, -8, high=1.1, c=jade)
    rail([(-12.4, 1.75), (-.8, 1.75)], zd, ochre)
    rail([(1.2, 1.75), (9.6, 1.75)], zd, ochre)
    # Up to her: a flight at the front, a gangway from the gallery at the back, a flight at her stern.
    run = (zd-FLOOR)/math.tan(math.radians(SLOPE))
    stairs(.2, 2.2+run, FLOOR, zd, 180, metal, 1.8, ochre, 'lr')
    floor(rect(.2, 1.95, 1.9, .7), zd, .2, deck, metal, metal)
    floor(rect(0, -9.6, 38, 2.6), zd, .26, deck, metal, metal)
    rail([(-19, -8.3), (3.2, -8.3)], zd, ochre)
    rail([(5.2, -8.3), (19, -8.3)], zd, ochre)
    rail([(-19, -10.9), (19, -10.9)], zd, ochre)
    floor(rect(4.2, -6.4, 1.9, 4.0), zd, .2, deck, metal, metal)
    for k in sides:
        rail([(4.2+k*.95, -8.3), (4.2+k*.95, -4.7)], zd, ochre)
    for x in range(-18, 19, 6):
        block(x, -8.5, FLOOR, zd-.26, .22, .22, frame)
    stairs(19+run, -9.6, 0, zd, 270, metal, 1.9, ochre, 'lr', slope=math.degrees(math.atan2(zd, run)))
    stairs(-19-run, -9.6, 0, zd, 90, metal, 1.9, ochre, 'lr', slope=math.degrees(math.atan2(zd, run)))
    # The back wall under the gallery, with benches along it.
    wall([(-20, -11.3), (20, -11.3)], FLOOR, 3.1, .3, shell, plaster, [Opening(-13, -11.3, 1.8, FLOOR, 2.7), Opening(8, -11.3, 1.8, FLOOR, 2.7), Opening(-5, -11.3, 4, 1.1, 2.6, 'open'), Opening(15, -11.3, 4, 1.1, 2.6, 'open')], glass, frame, closed=False)
    counter(-8, -10.4, FLOOR, 4, 0)
    counter(2.4, -10.4, FLOOR, 4, 0)
    rack(17.2, -10.3, FLOOR, 3.4, 0, 2.3, .8, crop=False)
    rack(-17.4, -10.3, FLOOR, 3.4, 0, 2.3, .8, crop=False)
    # The front floor: bays at both sides of the flight.
    for x in (-13, 13):
        with fine():
            for k in sides:
                box(x+k*2.9, 7.6, FLOOR+.02, .16, 8.4, .03, ochre)
    for x, y, h, c in ((-18.4, 9.0, 1.9, shell), (-18.4, 7.4, 1.1, jade), (18.4, 9.0, 1.9, jade), (18.2, 7.2, 1.1, canvas), (7.4, 9.6, 1.1, shell), (-7.2, 9.6, 1.1, canvas)):
        cases(x, y, FLOOR, rng.uniform(-8, 8), high=h, c=c)
    for i in range(5):
        box(-6.4, 6.2, .25+.17*i, 1.2, 4.6-.2*i, .13, wood, rng.uniform(-3, 3))
    solid(-6.4, 6.2, .5, 1.3, 4.6, 1.0)
    block(7.6, 6.0, FLOOR, .95, .9, 3.2, wood)
    with fine():
        for x in (-13, 0, 13):
            for y in (-5.6, 5.6):
                bar((x, y, 8.0), (x, y, 11), .02, frame, 3)
                lathe(x, y, [(.5, 7.8), (.12, 8.1)], jade, 9)
                lathe(x, y, [(.0, 7.72), (.34, 7.82)], strip, 9)
    spot('bay', -13, 7.4, FLOOR, 0)
    spot('bay', 13, 7.4, FLOOR, 0)
    spot('capture', 6.4, -1.4, zd+.02, 0)
    for i, (x, y) in enumerate(((-18.2, 5.0), (18, 4.6), (4.6, 10.0), (-4.4, 9.8))):
        spot('stock.%d' % i, x, y, FLOOR, 0)
    spot('work.0', -8, -8.9, FLOOR, 180)
    spot('work.1', 2.4, -8.9, FLOOR, 180)
    spot('work.2', 9.0, 6.0, FLOOR, 270)
    spot('work.3', 6.6, .4, zd+.02, 180)
    spot('post.0', -14, -9.6, zd+.02, 180)
    spot('post.1', 16, -9.6, zd+.02, 180)
    spot('door', -13, -12.7, 0, 180)
    spot('door', 8, -12.7, 0, 180)


@piece('Dredger: a silt boat of 28 m with a pump house, a boom and the arm that drinks the bottom', 12000)
def dredger():
    def lie(a, b, c):
        return Vector((a, b, c-1.0))
    barge_(lie, 28, 8.4, 2.5)
    z = 1.5
    solid(0, -2, .3, 8.2, 24, 2.4)
    solid(0, 11.2, .6, 4.6, 3.4, 2.2)
    body = round_rect(0, -6.6, 5.4, 7.0, 1.0, 1.2)
    wall(body, z, z+2.9, .25, shell, plaster, [Opening(0, -3.1, 1.6, z, z+2.4), Opening(2.7, -7, 3, z+1.0, z+2.2, 'glass'), Opening(-2.7, -7, 3, z+1.0, z+2.2, 'glass')], glass, frame)
    floor(grow(body, .5), z+3.15, .25, shell, ceil, jade)
    top = round_rect(0, -7.2, 3.2, 3.2, .8, 1)
    wall(top, z+3.15, z+5.3, .2, jade, plaster, [Opening(0, -5.6, 2.4, z+3.9, z+5.0, 'glass'), Opening(1.6, -7.2, 2.0, z+3.9, z+5.0, 'glass'), Opening(-1.6, -7.2, 2.0, z+3.9, z+5.0, 'glass')], glass, frame)
    floor(grow(top, .4), z+5.5, .2, shell, ceil, jade)
    mast(0, -8.2, z+5.5, 4.2, 2)
    counter(-1.4, -9.0, z, 2.2, 0)
    pump(0, .6, z, 90, .9)
    pipe([(0, 2.6, z+.8), (0, 4.4, z+1.0), (0, 8, z+1.2), (0, 13.5, z+.6)], .34, rust, 10)
    # The arm: a frame over the bow, a ladder that goes down into the water, a cutter at its end.
    for k in sides:
        bar((k*3.2, 6.6, z), (k*.7, 9.2, z+7.4), .17, ochre, 6)
        bar((k*3.2, 2.8, z), (k*.7, 9.2, z+7.4), .1, ochre, 6)
        bar((k*.8, 9, z+.6), (k*.8, 21, -3.4), .16, jade, 6)
        solid(k*2.3, 7.4, z+2.4, .5, 1.4, 4.8)
        with fine():
            bar((k*.7, 9.2, z+7.4), (k*.7, 19, -2.0), .035, frame, 4)
    with fine():
        for i in range(7):
            y = 10+1.6*i
            q = z+.6-(y-9)*.408
            bar((-.8, y, q), (.8, y+.8, q-.33), .06, jade, 4)
    pipe([(0, 9.4, z+1.3), (0, 21, -3.2)], .26, rust, 8)
    # The silt line: floats that carry it away over the stern.
    path = [(1.8, -13.8, z-.3), (2.4, -16, -.1), (4.4, -19, -.1), (8, -21, -.1), (12, -21.4, -.1)]
    pipe(path, .24, frame, 8)
    for x, y in ((2.6, -16.6), (5.2, -19.8), (8.6, -21.1), (11.8, -21.4)):
        lathe(x, y, [(.2, -.6), (.75, -.3), (.75, .1), (.2, .3)], ochre, 9)
    for k in sides:
        rail([(k*3.95, -12.8), (k*3.95, -3.0)], z, ochre)
        rail([(k*3.95, .6), (k*3.95, 8.4)], z, ochre)
        with fine():
            for y in (-10, -1.4, 6):
                lathe(k*4.35, y, [(.35, -.5), (.42, -.1), (.35, .4)], frame, 8)
    cases(2.6, 4.6, z, 12, high=1.1)


@piece('Timber for hulls: a stack of trunks between stakes, 9 m', 2600)
def logs():
    r = .42
    for j, n in enumerate((5, 4, 3)):
        for i in range(n):
            x = (i-(n-1)/2)*2*r*1.02
            z = .2+r+j*r*1.76
            q = r*rng.uniform(.86, 1.02)
            o = rng.uniform(-.35, .35)
            sk.tube([(x, -4.4+o, z), (x+rng.uniform(-.05, .05), 4.4+o, z)], q, oldbark, 9, smooth=True)
            for k in sides:
                spin_y(x, k*4.4+o, z, [(q, 0), (q*.9, .015*k), (.02, .02*k)], wood, 9, k)
        solid(0, 0, .2+r+j*r*1.76, n*2*r, 8.8, 2*r*.95)
    for y in (-2.8, 2.8):
        box(0, y, .08, 5.0, .3, .26, plank)
        for k in sides:
            bar((k*2.4, y, -.5), (k*2.3, y, 2.2), .09, plank, 5)


@piece('Sawn timber: planks in stacks under a leaning roof, 8 m', 3000)
def planks():
    for x, h, w in ((-2.2, 1.8, 2.0), (.6, 1.1, 2.2), (2.8, 1.5, 1.6)):
        n = round(h/.22)
        for i in range(n):
            box(x+rng.uniform(-.06, .06), rng.uniform(-.15, .15), .14+.22*i, w, 5.4+rng.uniform(-.3, .3), .15, (wood, plank)[i % 3 == 1])
        solid(x, 0, h/2, w, 5.4, h)
        for y in (-2, 0, 2):
            box(x, y, .03, w+.1, .2, .1, frame)
    for x in (-3.8, 4.0):
        for y, h in ((-2.6, 2.7), (2.6, 3.5)):
            bar((x, y, -.4), (x, y, h), .1, plank, 6)
            solid(x, y, h/2, .24, .24, h)
    box(.1, 0, 3.16, 8.8, 6.6, .12, jade, tilt=8.6, hard=True)
    with fine():
        for y in (-2, 2):
            box(.1, y, 3.02+.15*y, 8.4, .16, .16, wood)


@piece('Settling bed: silt from the river dries between sleeper walls, 12 by 8 m, a pipe spills into it', 2600)
def siltbed():
    for x, y, w, d in ((0, 3.9, 12.2, .3), (0, -3.9, 12.2, .3), (-6, 0, .3, 7.6), (6, 0, .3, 7.6)):
        for i in range(4):
            box(x+rng.uniform(-.04, .04), y+rng.uniform(-.04, .04), .14+.29*i, w, d, .27, (plank, wood, plank)[i % 3])
        solid(x, y, .5, w, d, 1.3)
    for x in (-6.1, -2, 2, 6.1):
        for y in (-4.1, 4.1):
            lathe(x, y, [(.15, -.6), (.14, 1.35)], bark, 6)
    rows = [[(x, y, .55+.45*math.exp(-((x+3.4)**2+(y+.6)**2)/7)+.09*math.sin(x*1.9+y)+.06*math.sin(y*2.7)) for x in [-5.9+11.8*i/12 for i in range(13)]] for y in [-3.8+7.6*j/7 for j in range(8)]]
    loft(rows, silt, closed=False)
    solid(0, 0, .3, 11.8, 7.6, .8)
    pipe([(-9.4, -.6, .3), (-7.4, -.6, .4), (-6.6, -.6, 1.7), (-4.6, -.6, 1.8), (-4.1, -.6, 1.5)], .24, rust, 8)
    with fine():
        bar((3, 3.0, .6), (3.6, 4.4, 1.9), .03, wood, 5)
        for x, y in ((4.8, -3), (4.2, 2.8), (-1, 3.2), (1.4, -3.2)):
            plant(x, y, .6, .4, 'reed', 2, .8)


# ---- Root Bend ----------------------------------------------------------------------------------------

@piece('Raised market: 58 m of deck a storey over the trucks, jade canvas between white ribs, a cart ramp at each end', 30000)
def market():
    z, hx, hy = 5.2, 27., 6.6
    # Under the deck: the store with two bays to the front, open passages at its ends.
    body = rect(0, -.6, 34, 12)
    fronts = [Opening(-13.5, 5.4, 5.6, FLOOR, 4.7), Opening(13.5, 5.4, 5.6, FLOOR, 4.7), Opening(4.5, 5.4, 2.0, FLOOR, 2.7)]
    floor(rect(0, 0, 2*hx, 2*hy+1), FLOOR, 1.6, pave, None, stone)
    wall(body, FLOOR, z-.35, .4, shell, plaster, fronts+[Opening(-17, -1, 1.8, FLOOR, 2.7), Opening(17, -1, 1.8, FLOOR, 2.7), Opening(-9, -6.6, 5, 1.2, 2.6, 'open'), Opening(9, -6.6, 5, 1.2, 2.6, 'open')], glass, frame)
    hole = (0, -2.0, 2.2, 8.6)
    floor(rect(0, 0, 2*hx, 2*hy), z, .35, wood, ceil, jade, holes=[hole])
    lip(rect(0, 0, 2*hx, 2*hy), z-.55, .5, .35)
    run = (z-FLOOR)/math.tan(math.radians(SLOPE))
    stairs(0, 2.2-run+.0, FLOOR, z, 0, metal, 1.8, ochre, 'lr')
    rail([(1.1, 2.0), (1.1, -6.3), (-1.1, -6.3), (-1.1, 2.0)], z, ochre)
    # The white ribs: they start outside at the ground, pass the deck and meet over it.
    xs = [-27+9*i for i in range(7)]
    prof = ((8.4, -1), (8.5, 2.5), (8.7, 5.4), (8.2, 8.2), (6.2, 10.4), (3.2, 11.7), (0, 12.2))
    for x in xs:
        for k in sides:
            pts = [Vector((x, k*y, q)) for y, q in prof]
            wide = [1.1, .9, .85, .8, .75, .7, .7]
            blade(pts, (1, 0, 0), wide, thick=.55, droop=.1, hard=False)
            solid(x, k*8.5, 3, .8, .8, 8)
            solid(x, k*7.4, 9, .7, 1.6, 2.6)
            with fine():
                bar((x, k*8.5, z-.5), (x, k*6.5, z-.3), .16, jade, 5)
                lathe(x, k*6.0, [(.02, 8.4), (.2, 8.6), (.02, 8.9)], amber, 6)
                bar((x, k*6.0, 8.9), (x, k*6.0, 10.4), .015, frame, 3)
    # Canvas in the fields between them; it sags, and its hem hangs over the edge of the deck.
    for a, b in zip(xs, xs[1:]):
        if a == -4.5:
            continue
        rows = []
        for y, q in ((8.6, 7.6), (7.7, 8.9), (5.9, 10.3), (3.1, 11.3), (0, 11.8), (-3.1, 11.3), (-5.9, 10.3), (-7.7, 8.9), (-8.6, 7.6)):
            rows.append([(a+.3+(b-a-.6)*i/5, y, q-.45*math.sin(math.pi*i/5)) for i in range(6)])
        for up in (True, False):
            loft([[(p[0], p[1], p[2]+(.02 if up else 0)) for p in r] for r in rows], (jade if up else canvas), closed=False, flip=up)
        for k in sides:
            solid((a+b)/2, k*6.6, 9.3, 8.4, 4.4, .2, 0, -k*36)
            solid((a+b)/2, k*2.2, 11.1, 8.4, 4.6, .2, 0, -k*13)
    # A round lantern at each end of the ridge, where the ramps come up.
    for k in sides:
        x = k*24.5
        pts = [Vector((k*u, 0, q)) for u, q in ((26.6, 11.2), (28.6, 11.5), (31, 12.4), (33.2, 14.2))]
        blade(pts, (0, 1, 0), [9, 7.4, 4.2, .4], thick=.3, droop=.16)
    # The ramps.
    long = 14.5
    for k in sides:
        fk.ramp(k*(hx+long), 0, FLOOR-.04, z, 270 if k > 0 else 90, 4.2, long, plank, shell, 1.0)
        for y in sides:
            rail([(k*(hx+long), y*2.0, FLOOR), (k*hx, y*2.0, z)], 0, ochre)
        rail([(k*(hx-.15), 2.1), (k*(hx-.15), hy-.2)], z, ochre)
        rail([(k*(hx-.15), -2.1), (k*(hx-.15), -hy+.2)], z, ochre)
        for u in (hx+3.5, hx+7):
            h = z*(1-(u-hx)/long)-.6
            for y in sides:
                block(k*u, y*1.7, -.6, h, .4, .4, shell)
    for y in sides:
        rail([(-hx+.2, y*(hy-.15)), (hx-.2, y*(hy-.15))], z, ochre)
    # Stalls and heaps of fruit along the deck.
    for i, (x, y) in enumerate(((-21.5, 4.8), (-15, 4.8), (-8, 4.8), (8, 4.8), (15, 4.8), (21.5, 4.8), (-18, -4.8), (-11, -4.8), (11, -4.8), (18, -4.8))):
        t = 180 if y > 0 else 0
        s = Set(x, y, z, t)
        s.box(0, 0, .42, 3.4, 1.0, .84, (wood, jade, wood)[i % 3], .04)
        s.solid(0, 0, 0, 1.0, 3.4, 1.0)
        for j in (-1, 0, 1):
            p = s.at(j*1.08, 0)
            if (i+j) % 3:
                heap(p.x, p.y, z+.95, .95, .8, 6, .12)
            else:
                box(p.x, p.y, z+.95, .9, .8, .2, plank)
                plant(p.x, p.y, z+1.0, .36, 'salad', 2, .4)
        with fine():
            p = s.at(1.5, .1)
            bar((p.x, p.y, z+.8), (p.x, p.y, z+1.9), .03, frame, 4)
            box(p.x, p.y, z+1.8, .5, .06, .34, canvas, t)
    for x, y, h, c in ((-24.6, -5, 1.1, jade), (-5, -5.2, 1.1, canvas), (5, -5.2, 1.9, shell), (24.6, -5.0, 1.1, canvas), (4, 5.2, 1.1, jade)):
        cases(x, y, z, rng.uniform(-7, 7), high=h, c=c)
    # The store below.
    for x, y, h, c in ((-14.8, -4.8, 1.9, shell), (-13, -5, 1.1, canvas), (14.8, -4.8, 1.9, jade), (13, -5, 1.1, shell), (-4.4, -4.8, 1.9, canvas), (4.4, -4.8, 1.1, jade), (-9.2, 3.6, 1.1, canvas), (9.2, 3.6, 1.1, shell)):
        cases(x, y, FLOOR, rng.uniform(-7, 7), high=h, c=c)
    counter(-4.4, 3.4, FLOOR, 2.8, 90)
    for k in sides:                                         # two walls part the bays from the stairs
        block(k*7.4, -2.9, FLOOR, z-.35, .25, 6.8, plaster)
    rack(4.0, 2.6, FLOOR, 3.6, 90, 2.4, .8, crop=False)
    with fine():
        for x in (-9, 9):
            for y in (-3, 3):
                box(x, y, z-.42, 3.2, .3, .08, strip)
    letters('ROOT BEND', -4.5, 5.42, 3.5, 1.1, 0, jade)
    spot('bay', -13.5, 1.6, FLOOR, 0)
    spot('bay', 13.5, 1.6, FLOOR, 0)
    for i, (x, y) in enumerate(((-12.4, -3.4), (12.4, -3.4), (-9.2, 0), (9.2, 0))):
        spot('stock.%d' % i, x, y, FLOOR, 0)
    spot('capture', 0, 4.4, z+.02, 0)
    spot('work.0', -3.2, 3.4, FLOOR, 270)
    for i, x in enumerate((-15, 8, 21.5)):
        spot('work.%d' % (i+1), x, 3.6, z+.02, 0)
    spot('work.4', -11, -3.5, z+.02, 180)
    spot('work.5', 18, -3.5, z+.02, 180)
    spot('post.0', -25.4, 3.2, z+.02, 0)
    spot('post.1', 25.4, -3.4, z+.02, 180)
    for x, y, t in ((-18.4, -1, 270), (18.4, -1, 90), (4.5, 6.8, 0)):
        spot('door', x, y, FLOOR, t)


@piece('Citrus tree of an orchard, 4.6 m, with ripe fruit', 1400)
def citrustree():
    a0 = rng.uniform(0, 360)
    for k in range(3):
        d = dir_(a0+120*k)
        sk.tube([(0, 0, 1.0), tuple(d*.5+Vector((0, 0, 1.9))), tuple(d*1.2+Vector((0, 0, 3.0)))], .08, bark, 5, smooth=True)
    lathe(0, 0, [(.24, -.4), (.15, .3), (.14, 1.4)], bark, 7)
    solid(0, 0, .9, .3, .3, 2.4)
    n = 30
    for k in range(n):
        a, u = 2.39996*k, 1-2*(k+.5)/n
        if u < -.72:
            continue
        rr = math.sqrt(1-u*u)
        m = Vector((rr*math.cos(a), rr*math.sin(a), u))
        c = Vector((m.x*1.65, m.y*1.65, 2.95+m.z*1.25))
        t = Matrix.Rotation(rng.uniform(0, 6.28), 3, m) @ m.orthogonal().normalized()
        w = m.cross(t)
        q = rng.uniform(1.5, 1.95)
        card(c-t*q/2, t*q+m*rng.uniform(-.3, .3), w*q, 'bough', sprig, lit=(m.x, m.y, m.z*.6+.7))
    for k in range(15):
        a, u = 2.39996*k+1, .55-1.25*(k+.5)/15
        rr = math.sqrt(1-u*u)
        fruit(rr*math.cos(a)*2.02, rr*math.sin(a)*2.02, 2.85+u*1.5, .12)
    with fine():
        for i in range(4):
            d = dir_(77*i)*rng.uniform(.6, 1.7)
            fruit(d.x, d.y, .1, .12)


@piece('Crates of the harvest, open and full', 2600)
def harvest():
    for x, y, z, t in ((-1.4, 0, 0, 4), (0, .1, 0, -3), (1.4, -.1, 0, 7), (-.7, .1, .72, 10)):
        s = Set(x, y, z, t)
        for a, b, w, d in ((0, .48, 1.25, .06), (0, -.48, 1.25, .06), (.6, 0, .06, .95), (-.6, 0, .06, .95)):
            for h in (.16, .4, .62):
                s.box(a, b, h, w, d, .18, plank)
        s.box(0, 0, .06, 1.2, .95, .08, wood)
        s.solid(0, 0, 0, .72, 1.28, 1.04)
        p = s.at(0, 0)
        heap(p.x, p.y, z+.6, 1.05, .8, 5, .13)
    with fine():
        lathe(1.6, 1.3, [(.3, 0), (.4, .45), (.36, .47), (.28, .2)], straw, 9)
        heap(1.6, 1.3, .38, .45, .45, 3, .12)
        for x, y in ((.4, 1.2), (.8, .95), (-1.9, 1.0)):
            fruit(x, y, .1, .12)


@piece('Juice mill: three tall vats, a screw press, a sorting belt under a white scallop, a chimney of steel', 14000)
def juicemill():
    W, D = 24., 16.
    floor(rect(0, 0, W, D), FLOOR, 1.6, slate, None, stone)
    # Three vats at the back that stand higher than the house.
    for i, x in enumerate((-7.6, 0, 7.6)):
        y, h = -4.2, (9.4, 11.2, 9.4)[i]
        lathe(x, y, [(2.3, FLOOR), (2.3, .5), (2.0, .6)], stone, 20)
        lathe(x, y, [(2.0, .6), (2.35, 1.3), (2.35, h-1.6), (2.5, h-1.5), (2.5, h-1.3)], shell, 20)
        lathe(x, y, [(2.5, h-1.3), (1.5, h-.4), (.4, h), (.4, h+.5), (.05, h+.6)], jade, 20)
        for z in (3.0, 5.4, 7.6):
            lathe(x, y, [(2.36, z-.12), (2.46, z), (2.36, z+.12)], jade, 20)
        fk.disc_solid(x, y, 2.35, 0, h-.4, 8)
        with fine():
            box(x, y+2.36, 2.2, .5, .06, 2.4, glass)
            box(x, y+2.33, 1.8, .42, .06, 1.6, citrus)
            bar((x+1.2, y+2.1, .6), (x+1.2, y+2.1, h-1.4), .04, frame, 4)
    pipe([(-7.6, -4.2, 9.6), (-7.6, -4.2, 10.4), (-3.8, -4.2, 10.6), (-1.6, -4.2, 9.4)], .2, metal, 8)
    pipe([(7.6, -4.2, 9.6), (7.6, -4.2, 10.4), (3.8, -4.2, 10.6), (1.6, -4.2, 9.4)], .2, metal, 8)
    # The scallop over the front floor.
    for i, x in enumerate((-9, -3, 3, 9)):
        pts = [Vector((x, y, z)) for y, z in ((-2.4, 4.4), (-.6, 5.5), (2, 6.1), (5, 6.2), (8, 6.0), (9.6, 6.6), (10.6, 7.6))]
        blade(pts, (1, 0, 0), [3.6, 5.6, 6.3, 6.3, 5.8, 3.6, .4], thick=.3, droop=.2)
        bar((x, 7.2, FLOOR), (x, 7.2, 5.6), .16, jade, 7)
        solid(x, 7.2, 2.8, .32, .32, 5.6)
        with fine():
            for u in sides:
                bar((x, 7.2, 4.4), (x+u*1.7, 7.2, 5.5), .08, jade, 5)
    wall([(12, -7.6), (12, 7.6)], FLOOR, 3.6, .35, shell, plaster, [Opening(12, 4.4, 1.9, FLOOR, 2.7), Opening(12, 0, 3.4, 1.1, 2.5, 'open')], glass, frame, closed=False)
    wall([(-12, 7.6), (-12, -7.6)], FLOOR, 3.6, .35, shell, plaster, [Opening(-12, 4.4, 1.9, FLOOR, 2.7), Opening(-12, 0, 3.4, 1.1, 2.5, 'open')], glass, frame, closed=False)
    wall([(12, 7.6), (3.6, 7.6)], FLOOR, 1.1, .3, shell, plaster, [], None, None, closed=False)
    wall([(-3.6, 7.6), (-12, 7.6)], FLOOR, 1.1, .3, shell, plaster, [], None, None, closed=False)
    # The belt from the crates to the press, the press, the bottling bench.
    s = Set(-6.6, 2.4, FLOOR, 0)
    s.box(0, 0, .85, 6.4, .9, .12, frame)
    s.solid(0, 0, 0, 1.1, 6.4, .95)
    for a in (-2.8, 0, 2.8):
        s.box(a, 0, .4, .12, .8, .8, metal)
    for k in sides:
        s.box(0, k*.47, .98, 6.4, .06, .2, jade)
    fruit_ = [rng.uniform(-.28, .28) for _ in range(15)]          # five in a row that comes again, so that it never jumps
    with fk.moving('step', 'x', 2.1, 0, 0, 25):
        for i in range(10):
            fruit(-9.6+.42*i, 2.4+fruit_[i % 5], 1.04, .13)
    for k in (-9.7, -3.5):                                         # hoods where the fruit comes from and goes
        s.box(k+6.6, 0, 1.2, .5, 1.0, .5, jade, .06)
    x, y = -1.6, 2.4
    lathe(x, y, [(1.0, FLOOR), (1.0, .9), (1.15, 1.0), (1.15, 1.2)], metal, 16)
    with fine():
        for i in range(12):
            a = math.tau*i/12
            bar((x+.9*math.cos(a), y+.9*math.sin(a), 1.2), (x+.9*math.cos(a), y+.9*math.sin(a), 2.4), .06, wood, 4)
        for k in sides:
            bar((x+k*1.25, y, FLOOR), (x+k*1.25, y, 3.6), .11, jade, 6)
        box(x, y, 3.6, 2.9, .5, .4, jade, bevel=.06)
        lathe(x, y, [(.85, 2.2), (.85, 2.4), (.1, 2.45)], metal, 14)
    with fk.moving('turn', 'z', x, y, 0, 35), fine():               # the screw and its bar
        bar((x, y, 2.3), (x, y, 4.4), .12, metal, 8)
        bar((x-1.0, y, 4.4), (x+1.0, y, 4.4), .05, ochre, 5)
    solid(x, y, 1.8, 2.7, 2.1, 3.6)
    counter(6.4, 2.6, FLOOR, 5.4, 180)
    with fine():
        for i in range(9):
            lathe(4.2+.5*i, 2.9, [(.1, 1.1), (.1, 1.36), (.04, 1.5)], citrus, 7)
    for x, y, h in ((-10.4, 6.2, 1.1), (10.6, 6.0, 1.9), (10.8, -1.6, 1.1)):
        cases(x, y, FLOOR, rng.uniform(-7, 7), high=h, c=canvas)
    # The boiler and its chimney outside at one end.
    lathe(-10.4, -5.4, [(1.0, FLOOR), (1.0, 2.6), (.5, 3.2), (.42, 12.6), (.55, 12.7), (.55, 13.2), (.4, 13.2)], metal, 12)
    fk.disc_solid(-10.4, -5.4, .9, 0, 3, 6)
    solid(-10.4, -5.4, 8, .8, .8, 10)
    rail([(-11.8, -7.7), (11.8, -7.7)], FLOOR, ochre)
    spot('work.0', -7.6, 3.8, FLOOR, 180)
    spot('work.1', 6.4, 4.2, FLOOR, 180)
    spot('work.2', 3.2, -1.2, FLOOR, 180)
    spot('post.0', 0, 6.2, FLOOR, 0)
    spot('door', 13.4, 4.4, 0, 90)
    spot('door', -13.4, 4.4, 0, 270)


@piece('Root arch: living roots of the old forest that were led over the road, 26 m wide, lanterns hang in them', 16000)
def rootarch():
    n, R, H = 26, 10.4, 11.6
    def spine(t):
        return Vector((-R*math.cos(math.pi*t)*(1+.12*math.sin(math.pi*t)), 0, -1.2+(H+1.2)*math.sin(math.pi*t)**.72))
    for j in range(5):
        ph, r = math.tau*j/5, (1.0, .8, .9, .7, .85)[j]
        pts, rad = [], []
        for i in range(n+1):
            t = i/n
            u = ph+t*5.2
            spread = 1.9-1.0*math.sin(math.pi*t)
            c = spine(t)
            pts.append(c+Vector((math.cos(u)*spread*(.55 if .15 < t < .85 else .8), math.sin(u)*spread, abs(math.sin(u*2))*.3)))
        sk.tube(pts, r*.62, oldbark, 8, smooth=True)
    for k in sides:                                         # the feet, that take hold of the ground
        for i in range(6):
            a = math.radians(-70+28*i)
            d = Vector((k*math.cos(a), math.sin(a), 0))
            b = Vector((k*R, 0, 0))
            sk.tube([b+d*.6+Vector((0, 0, 3.0-.3*(i % 2))), b+d*1.8+Vector((0, 0, 1.2)), b+d*3.4+Vector((0, 0, .15)), b+d*rng.uniform(4.6, 6.2)+Vector((0, 0, -.6))], .42, oldbark, 6, smooth=True)
        solid(k*(R+.3), 0, 2.4, 3.4, 4.0, 6)
        solid(k*(R+.3), 0, .3, 5.6, 6.2, 1.6)
    for i in range(3, n-3, 2):
        a, b = spine(i/n), spine((i+2)/n)
        beam(a, b, 3.0, 2.6)
    for i in range(16):                                     # leaves on its back
        t = .16+.68*i/15
        c = spine(t)
        for q in range(3):
            tuft(c.x+rng.uniform(-.8, .8), rng.uniform(-1.4, 1.4), c.z+rng.uniform(.4, 1.1), rng.uniform(.8, 1.5))
        if i % 2:
            y = rng.uniform(-1.3, 1.3)
            plant(c.x, y, c.z+.9, 1.3, 'bough', 3, 1.2)
    with fine():
        for i in range(9):
            t = .24+.52*i/8
            c = spine(t)
            y = (-1)**i*.9
            l = 1.0+.7*(i % 3)
            bar((c.x, y, c.z-.8), (c.x, y, c.z-.8-l), .02, straw, 3)
            q = c.z-.8-l
            lathe(c.x, y, [(.03, q), (.2, q-.12), (.22, q-.42), (.03, q-.56)], amber, 8)
            tuft(c.x+.5, -y, c.z-.75, .6)
            plant(c.x-.3, -y, c.z-.5, .5, 'reed', 2, -1.5)


# ---- Moss and Lichen ----------------------------------------------------------------------------------

@piece('Tree blind: a hut of the watch round the trunk of the oldest tree, 19 m, moss and shelf fungus on it', 16000)
def treeblind():
    prof = [(2.5, -1), (1.75, .5), (1.45, 2), (1.3, 5), (1.25, 8), (1.0, 11), (.7, 13.4)]
    rings = []
    for r, z in prof:
        t = (z+1)/14
        cx, cy = .3*math.sin(t*3), .6*t*t
        rings.append([(cx+r*(1+.13*math.sin(5*a+z*.35)+.06*math.sin(9*a))*math.cos(a), cy+r*(1+.13*math.sin(5*a+z*.35)+.06*math.sin(9*a))*math.sin(a), z) for a in [math.tau*i/22 for i in range(22)]])
    loft(rings, oldbark)
    fk.disc_solid(0, 0, 1.5, -1, 12, 8)
    for i in range(8):
        a = math.radians(45*i+rng.uniform(-9, 9))
        d = Vector((math.cos(a), math.sin(a), 0))
        l = rng.uniform(3.6, 5.6)
        sk.tube([d*1.0+Vector((0, 0, 1.9)), d*1.9+Vector((0, 0, .7)), d*l*.75+Vector((d.y*.6, -d.x*.6, .2)), d*l+Vector((0, 0, -.5))], .36, oldbark, 6, smooth=True)
        if i % 2:
            tuft(d.x*2.2, d.y*2.2, .5, .7)
            plant(d.x*3, d.y*3, 0, .7, 'fern', 3, .9)
    ends = []
    for i in range(7):
        a = math.radians(360/7*i+14)
        d = Vector((math.cos(a), math.sin(a), 0))
        l = 5.4+(i % 3)*.9
        z = 9.6+(i % 2)*1.7
        e = d*l+Vector((0, 0, z+4.2+(i % 3)*.8))
        sk.tube([Vector((0, .4, z)), d*l*.45+Vector((0, 0, z+1.4)), e], .3, oldbark, 6, smooth=True)
        ends.append((e, 3.8))
    ends.append((Vector((-.4, .6, 16.6)), 4.8))
    for e, r in ends:
        for k in range(24):
            a, u = 2.39996*k, 1-2*(k+.5)/24
            rr = math.sqrt(1-u*u)
            m = Vector((rr*math.cos(a), rr*math.sin(a), u))
            c = e+Vector((m.x*r*.75, m.y*r*.75, m.z*r*.45))
            t = Matrix.Rotation(rng.uniform(0, 6.28), 3, m) @ m.orthogonal().normalized()
            q = rng.uniform(2.3, 3.0)
            card(c-t*q/2, t*q+m*rng.uniform(-.5, .5), m.cross(t)*q, 'bough', sprig, lit=(m.x, m.y, m.z*.6+.7))
    with fine():                                            # moss that hangs, fungus like shelves
        for e, r in ends[:7]:
            for o in (-.7, .8):
                card((e.x*.8+o, e.y*.8, e.z-.8), (0, .1, -2.4), (.9, .3, 0), 'ivy', sprig)
        for i, (a, z) in enumerate(((20, 2.2), (35, 2.9), (12, 3.5), (200, 1.6), (212, 2.4), (300, 3.8), (290, 7.8))):
            d = dir_(a)*1.42
            lathe(d.x, d.y, [(.05, z-.12), (.5, z), (.42, z+.07), (.02, z+.12)], canvas if i % 2 else rust, 9)
    for a, z, r in ((80, 2.4, .8), (140, 1.6, .9), (330, 3.0, .7)):
        d = dir_(a)*1.45
        tuft(d.x, d.y, z, r)
    # The blind: a deck round the trunk with a boarded wall to look over, under a green cone.
    z = 5.6
    ring = round_(0, 0, 4.3, 14, math.pi/14)
    floor(ring, z, .26, plank, wood, wood, holes=[(0, 0, 3.0, 3.0)])
    for i in range(7):
        d = dir_(360/7*i)
        bar((d.x*1.3, d.y*1.3, z-2.2), (d.x*3.9, d.y*3.9, z-.2), .13, bark, 6)
    st = 180
    d = dir_(st)
    run = z/math.tan(math.radians(SLOPE))
    f = d*(4.15+run)
    stairs(f.x, f.y, 0, z, st+180, plank, 1.6, straw, 'lr')
    L = length(ring)
    e = nearest(ring, *(d*4.3).xy)
    way_ = [at(ring, (e+1.05+(L-2.1)*i/24) % L) for i in range(25)]
    for i, (a, b) in enumerate(zip(way_, way_[1:])):
        a, b = Vector(a), Vector(b)
        m, v = (a+b)/2, b-a
        t = math.degrees(math.atan2(-v.y, v.x))
        h = 1.15 if i % 6 else 1.9
        for q in range(4 if h < 1.5 else 7):
            box(m.x, m.y, z+.14+.27*q, v.length+.04, .07, .24, (plank, wood, plank)[(q+i) % 3], t)
        solid(m.x, m.y, z+h/2, v.length+.02, .12, h, t)
    for i in range(7):
        d = dir_(360/7*i+26)
        bar((d.x*4.05, d.y*4.05, z), (d.x*4.05, d.y*4.05, z+2.9), .07, bark, 5)
    rows = [round_(0, .15, r, 14, math.pi/14) for r in (5.3, 3.4, 1.45)]
    rows = [[(x, y, q-.18*(i % 2)*(j == 0)) for i, (x, y) in enumerate(r)] for j, (r, q) in enumerate(zip(rows, (z+2.5, z+3.5, z+4.7)))]
    loft(rows, netting)
    loft([[(x*.985, y*.985, q-.07) for x, y, q in r] for r in rows], canvas, flip=True)
    solid(0, 0, z+3.6, 6.4, 6.4, .9)
    with fine():
        lathe(1.9, 1.9, [(.02, z+2.2), (.16, z+2.3), (.16, z+2.6), (.02, z+2.7)], amber, 7)
        box(-2.6, 2.2, z+.75, 1.4, .8, .07, wood, 45)
        for k in sides:
            bar((-2.6+k*.4, 2.2+k*.4, z), (-2.6+k*.4, 2.2+k*.4, z+.75), .04, wood, 4)
        bar((2.4, 2.6, z), (2.4, 2.6, z+1.4), .03, frame, 4)
        bar((2.2, 2.4, z+1.45), (2.8, 3.0, z+1.6), .09, frame, 7)
    spot('post.0', 1.6, 2.6, z+.02, 20)
    spot('work.0', 3.0, -.6, z+.02, 90)


def rover_(x, y, z, turn):
    """A field rover with six wheels, up on jacks: one wheel off, its lid open."""
    s = Set(x, y, z, turn)
    s.box(0, 0, 1.15, 2.3, 5.8, .7, shell, .15)
    s.box(0, -.6, 1.95, 2.1, 4.0, 1.0, shell, .25)
    s.box(0, 1.55, 1.95, 1.9, .1, .75, glass, 0, 20)
    s.box(0, -.7, 2.5, 1.7, 3.2, .1, frame)
    s.box(0, 0, .85, 2.0, 5.4, .3, frame)
    for k in sides:
        s.box(k*1.1, -.7, 2.0, .06, 2.8, .5, night)
        s.box(k*1.17, 0, 1.2, .06, 5.0, .22, jade)
        for i, b in enumerate((-1.9, 0, 1.9)):
            if k > 0 and i == 2:
                continue
            p = s.at(k*1.25, b)
            q = Vector((s.u.x, s.u.y, 0))*.22
            sk.tube([Vector((p.x, p.y, z+.72))-q, Vector((p.x, p.y, z+.72))+q], .58, frame, 14)
            sk.tube([Vector((p.x, p.y, z+.72))+q*k*1.02, Vector((p.x, p.y, z+.72))+q*k*1.1], .28, metal, 10)
    p = s.at(1.25, 1.9)
    lathe(p.x, p.y, [(.28, z), (.12, z+.12), (.1, z+.7), (.2, z+.75)], rust, 8)
    p = s.at(2.2, 2.6)
    lathe(p.x, p.y, [(.52, z), (.6, z+.1), (.6, z+.34), (.52, z+.44), (.26, z+.44), (.26, z+.1)], frame, 14)
    s.box(0, 2.9, 2.2, 1.8, .08, 1.1, shell, .02, 25)
    s.box(0, 2.45, 1.55, 1.4, .7, .24, metal)
    with fine():
        for i in range(3):
            s.box(-.5+.5*i, -1.0, 2.75, .44, .9, .36, (rust, canvas, jade)[i], .05)
    s.solid(0, 0, .5, 2.5, 2.5, 5.9)


@piece('Field bay: a green net over poles, a rover on jacks, benches, stock, room for a truck; the heart of a camp in the woods', 14000)
def fieldbay():
    w, d = 18., 13.
    for i in range(26):                                     # a floor of logs and grating on the wet ground
        box(-w/2+.35+w/26*i, rng.uniform(-.1, .1), -.02+rng.uniform(-.01, .01), w/26-.04, d+rng.uniform(-.2, .2), .2, (plank, plank, wood)[i % 3])
    solid(0, 0, -.12, w, d, .4)
    poles = [(-8.2, 5.8, 3.6), (0, 6.2, 4.9), (8.2, 5.8, 5.2), (-8.2, -5.8, 3.2), (0, -6.0, 3.6), (8.2, -5.8, 3.4), (-2.9, 0, 6.6), (1.3, 1.9, 6.9)]
    def high(x, y):
        s = t = 0
        for a, b, h in poles:
            q = 1/(((x-a)**2+(y-b)**2)+.25)**1.1
            s, t = s+q*h, t+q
        return s/t-.25
    nx, ny = 14, 10
    grid = [[(-9.6+19.2*i/nx, -7.2+14.4*j/ny, 0) for i in range(nx+1)] for j in range(ny+1)]
    grid = [[(x, y, high(x, y)-.5*((abs(x)/9.6)**6+(abs(y)/7.2)**6)) for x, y, _ in r] for r in grid]
    loft(grid, netting, closed=False)
    loft([[(x, y, z-.02) for x, y, z in r] for r in grid], canvas, closed=False, flip=True)
    solid(0, 0, 4.8, 15, 10, .5)
    with fine():                                            # leaves tied into the net
        for i in range(46):
            r = rng.choice(grid[1:-1])
            x, y, z = rng.choice(r[1:-1])
            tuft(x+rng.uniform(-.5, .5), y+rng.uniform(-.5, .5), z+.05, rng.uniform(.35, .75), flat=.5)
    for a, b, h in poles:
        bar((a, b, -.4), (a, b, h), .1, bark, 6)
        solid(a, b, h/2, .24, .24, h)
        if abs(b) > 5:
            with fine():
                o = 1 if b > 0 else -1
                bar((a, b, h-.1), (a*1.08, b+o*2.4, 0), .015, straw, 3)
    rover_(-4.8, .6, .08, 180)
    counter(.7, -4.8, .08, 3.2, 0)
    n = 9                                                   # a canvas curtain between the rover and the truck
    folds = [[(-1.9+.09*math.sin(i*2.3), -1.3+6.6*i/n, z) for i in range(n+1)] for z in (.25, 2.9)]
    for up in (True, False):
        loft([[(x+(.01 if up else -.01), y, z) for x, y, z in r] for r in folds], canvas if up else straw, closed=False, flip=not up)
    bar((-1.9, -1.4, 2.95), (-1.9, 5.4, 2.95), .03, frame, 4)
    solid(-1.9, 2.0, 1.5, .14, 6.6, 3)
    counter(.4, .4, .08, 2.6, 90)
    rack(-7.6, -4.6, .08, 2.2, 0, 2.0, .7, crop=False)
    rack(7.9, -3.2, .08, 3.4, 90, 2.0, .7, crop=False)
    for x, y, h, c in ((7.8, 1.6, 1.1, jade), (3.0, -5.0, 1.1, shell), (-8.0, 3.8, 1.1, canvas), (7.8, 3.4, 1.9, shell)):
        cases(x, y, .08, rng.uniform(-9, 9), high=h, c=c)
    with fine():
        for x, y in ((-4.8, 2), (4.4, 1.8), (-.6, -4)):
            z = high(x, y)-.3
            bar((x, y, z), (x, y, z-1.0), .015, frame, 3)
            lathe(x, y, [(.04, z-1.5), (.2, z-1.35), (.2, z-1.05), (.04, z-.95)], amber, 8)
    spot('bay', 4.4, 2.6, .1, 0)
    spot('capture', 1.8, -2.2, .1, 0)
    spot('stock.0', 6.3, -3.2, .1, 0)
    spot('stock.1', 4.6, -4.6, .1, 0)
    spot('work.0', .7, -3.5, .1, 180)
    spot('work.1', -.8, .4, .1, 90)
    spot('post.0', -6.6, -2.8, .1, 200)
    spot('door', -3.4, -7.6, 0, 180)
    spot('door', -10.2, 4.4, 0, 270)


@piece('Field hut: a white shell of 8 m with a porthole and three small petals; a desk, a bunk, shelves', 7000)
def hut():
    r = 4.0
    body = round_(0, 0, r, 20, math.pi/20)
    doors = [Opening(0, r, 1.5, FLOOR, 2.5), Opening(-r*.72, -r*.7, 1.5, FLOOR, 2.5)]
    looks = [Opening(r, .2, 1.8, 1.1, 2.1, 'open'), Opening(-r, 1.0, 1.6, 1.1, 2.1, 'glass'), Opening(2.0, -3.4, 1.4, 1.1, 2.1, 'glass')]
    base(body)
    floor(body, FLOOR, 1.5, slate)
    wall(body, FLOOR, 3.0, .3, shell, plaster, doors+looks, glass, frame)
    lathe(0, 0, [(4.35, 2.95), (4.45, 3.15), (4.2, 3.35)], jade, 24)
    lathe(0, 0, [(4.2, 3.35), (3.4, 3.9), (1.9, 4.35)], shell, 24)
    spin(0, 0, [(1.9, 4.35), (1.3, 4.75), (.05, 5.0)], glass, 16)
    lathe(0, 0, [(3.9, 2.95), (1.9, 4.2)], ceil, 20)
    fk.disc_solid(0, 0, 4.2, 3.0, 3.6, 10)
    fk.disc_solid(0, 0, 2.4, 3.6, 4.7, 8)
    for i in range(3):
        a = 120*i+60
        d = dir_(a)
        pts = [d*x+Vector((0, 0, z)) for x, z in ((1.0, 5.1), (2.2, 5.0), (3.6, 4.6), (4.9, 4.2), (5.9, 4.3), (6.6, 4.9))]
        blade(pts, dir_(a+90), [1.2, 3.0, 4.3, 3.8, 2.0, .2], thick=.2, droop=.12, hard=False)
        solid(d.x*4.6, d.y*4.6, 4.3, 2.8, 2.6, .3, a)
        bar((d.x*5.0, d.y*5.0, -.3), (d.x*5.0, d.y*5.0, 4.0), .09, jade, 6)
        solid(d.x*5.0, d.y*5.0, 1.9, .2, .2, 4)
    counter(2.2, -1.4, FLOOR, 2.4, 120)
    rack(-2.7, 1.5, FLOOR, 1.8, 300, 2.1, .5, crop=False)
    block(1.7, 2.1, FLOOR, .5, .9, 1.9, wood, 40)
    with fine():
        box(1.7, 2.1, .58, .8, 1.8, .16, canvas, 40, bevel=.05)
        lathe(0, 0, [(.02, 3.1), (.3, 3.2), (.05, 3.5)], warm, 9)
    entry(body, doors[0], FLOOR, .9)
    tuft(-3.9, -2.2, 0, .8)
    plant(3.6, 3.4, 0, .8, 'fern', 3, .9)
    spot('work.0', 1.2, -.8, FLOOR, 120)
    spot('door', 0, r+1.3, 0, 0)
    spot('door', dir_(225).x*(r+1.2), dir_(225).y*(r+1.2), 0, 225)


@piece('Well in the bog: a pump on a raft of logs, a filter drum, a pipe that comes up from below', 3500)
def bogpump():
    for i in range(9):
        sk.tube([(-2.7, -2.4+.6*i, .05), (2.7, -2.4+.6*i, .05)], .27, oldbark, 7, smooth=True)
    box(0, 0, .3, 5.4, 5.2, .1, plank)
    solid(0, 0, .1, 5.4, 5.3, .5)
    pump(-.3, -.8, .35, 0, .8)
    lathe(1.8, 1.4, [(.75, .35), (.75, 1.9), (.4, 2.2), (.1, 2.3)], shell, 14)
    lathe(1.8, 1.4, [(.77, .9), (.82, 1.0), (.77, 1.1)], jade, 14)
    fk.disc_solid(1.8, 1.4, .75, .3, 2.2, 6)
    pipe([(-.9, -.8, 1.0), (-1.9, 1.2, 1.0), (-1.9, 1.6, .4), (-1.9, 1.6, -1)], .16, metal, 7)
    pipe([(.8, -.8, 1.0), (1.8, .2, 1.1), (1.8, .8, 1.2)], .14, metal, 7)
    with fine():
        bar((-2.4, -2.2, .3), (-2.4, -2.2, 2.6), .05, wood, 5)
        lathe(-2.4, -2.2, [(.03, 2.3), (.16, 2.4), (.16, 2.7), (.03, 2.8)], amber, 7)
        plant(2.6, -2.4, 0, .8, 'reed', 3, 1.4)
        plant(-2.8, 2.4, 0, .7, 'reed', 3, 1.2)
    box(0, 2.75, .12, 1.4, .5, .22, plank)
    solid(0, 2.75, .12, 1.4, .5, .22)
    spot('work.0', -.2, 1.2, .37, 180)


def graniteform(x, y, z, w, d, h, seed_=0, cuts=3, turn=0.):
    """A granite boulder: like a mossy one, grey, with yellow lichen in round crusts."""
    import bmesh
    from mathutils import noise
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=cuts, radius=1)
    o = Vector((seed_*5.3, seed_*2.7, seed_*1.9))
    r = Matrix.Rotation(math.radians(-turn), 3, 'Z')
    for v in bm.verts:
        p = v.co.copy()
        m = max(abs(p.x), abs(p.y), abs(p.z))
        p = p.lerp(p/m, .66)
        p *= 1+noise.noise(p*1.1+o)*.24+noise.noise(p*2.9+o)*.09
        v.co = r @ Vector((p.x*w/2, p.y*d/2, p.z*h/2))+Vector((x, y, z))
    bm.verts.ensure_lookup_table()
    dice = random.Random(seed_*31+7)
    round_spots = []                                                        # it grows in discs, more than one in a place
    for _ in range(max(3, int(w*h/9))):
        c = dice.choice(bm.verts[:]).co.copy()
        for _ in range(3):
            round_spots.append((c+Vector([dice.uniform(-.09, .09)*w for _ in range(3)]), dice.uniform(.16, .5)*min(1.6, (w*h)**.5/5)))

    def yellow_(q, n):
        return min(max(r_-(q-c).length for c, r_ in round_spots)+.16*noise.noise(q*3.1+o), (n.z+.25)*2)
    crusted(bm, granite_, [(lichen, yellow_), (green, lambda q, n: min(n.z-.55, -.36-noise.noise(q*.75+o)+.12*noise.noise(q*2.7+o)))])
    bm.free()


@piece('Granite with lichen: a boulder of 12 m, 7 m high, and what fell off it', 4000)
def granite():
    for x, y, w, d, h, s, q in ((0, 0, 10.4, 7.6, 11, 1, 4), (4.9, 2.4, 4.4, 3.6, 4.6, 2, 2), (-5.1, 1.9, 3.4, 4.0, 3.4, 3, 2), (1.4, 4.5, 2.6, 2.2, 1.9, 4, 2)):
        graniteform(x, y, h*.12, w, d, h, s, q)
        solid(x, y, h*.09, w*.84, d*.84, h*.96)
    for x, y in ((3, 4.4), (-3.2, 4.0), (6.4, .2)):
        plant(x, y, -.05, .7, 'bough', 2, .8)


@piece('Granite with lichen: a boulder of 5 m, good cover', 1500)
def granite_s():
    graniteform(0, 0, .6, 5.0, 3.8, 4.4, 7, 3)
    solid(0, 0, .55, 4.2, 3.1, 4.2)
    graniteform(2.8, 1.2, .1, 1.8, 1.6, 1.5, 8, 1)
    solid(2.8, 1.2, .1, 1.4, 1.2, 1.4)


@piece('Under the granite: two boulders with a slab across, a workshop with a tarp below it, steps up to a lookout on top', 14000)
def overhang():
    # The boulders stand left and right, the slab lies on them; one walks through from the front to the back.
    for x, y, w, d, h, s, t in ((-7.6, -1.6, 6.4, 9.4, 12.4, 11, 4), (7.8, -1.2, 6.6, 9.0, 12.0, 12, -5)):
        graniteform(x, y, .3, w, d, h, s, 4, turn=t)
        solid(x, y, .2, w*.9, d*.9, h*.9, t)
    graniteform(0, -2.4, 6.3, 16.5, 8.8, 2.8, 13, 4)
    solid(0, -2.4, 6.2, 14.6, 7.4, 2.4)
    for x, y, w, d, h, s in ((-9.6, 4.4, 3.6, 3.2, 3.4, 14), (10.2, 4.2, 4.0, 3.4, 4.0, 15), (6.6, -6.2, 3.4, 2.6, 3.2, 16)):
        graniteform(x, y, h*.12, w, d, h, s, 2)
        solid(x, y, h*.1, w*.84, d*.84, h*.96)
    # The floor and the tarp in front of it.
    floor(rect(0, .6, 9.2, 13.4), FLOOR, .6, pave, None, stone)
    rows = []
    for j, (y, z) in enumerate(((1.4, 6.2), (3.4, 5.6), (5.8, 5.3), (8.4, 5.5))):
        rows.append([(-6+12*i/8, y, z-.5*math.sin(math.pi*i/8)*(j > 0)+.25*(abs(i-4)/4)**2) for i in range(9)])
    for up in (True, False):
        loft([[(x, y, z+(.02 if up else 0)) for x, y, z in r] for r in rows], canvas if up else straw, closed=False, flip=up)
    solid(0, 5, 5.3, 11.6, 7, .5)
    for k in sides:
        bar((k*5.8, 8.2, -.3), (k*5.8, 8.2, 5.7), .09, frame, 6)
        solid(k*5.8, 8.2, 2.8, .2, .2, 5.6)
        with fine():
            bar((k*5.8, 8.2, 5.6), (k*7.6, 10.6, 0), .015, straw, 3)
    counter(-3.6, -3.0, FLOOR, 3.6, 90)
    rack(-3.4, 1.2, FLOOR, 2.8, 90, 2.3, 1.0, crop=False)
    rack(3.8, -3.4, FLOOR, 3.2, 90, 2.3, .7, crop=False)
    rack(3.8, .4, FLOOR, 2.6, 90, 2.3, .7)
    cases(3.6, 5.6, FLOOR, 8, high=1.1)
    cases(-3.8, 4.4, FLOOR, -6, high=1.1, c=jade)
    for i in range(9):                                      # boards against the wind from behind
        box(-.7+.61*i, -5.2, 2.0+rng.uniform(-.08, .08), .58, .1, 3.9, (plank, wood, plank)[i % 3])
    solid(1.8, -5.2, 2, 5.6, .16, 4)
    for i in range(4):
        box(-4.7+.55*i, -5.2, 2.0+rng.uniform(-.08, .08), .52, .1, 3.9, (wood, plank)[i % 2])
    solid(-3.9, -5.2, 2, 2.2, .16, 4)
    with fine():
        for y in (-4, 0, 4):
            z = 4.7
            bar((0, y, z+.4), (0, y, z), .015, frame, 3)
            lathe(0, y, [(.3, z-.2), (.08, z)], jade, 9)
            lathe(0, y, [(.0, z-.28), (.2, z-.18)], strip, 8)
        pipe([(4.3, -5.4, 0), (4.3, -5.4, 4.4), (4.0, -5.4, 4.8)], .1, metal, 6)
    # Up on the slab: steps cut along the west boulder's back, sandbags at the edge.
    z = 7.55
    floor(rect(0, -2.2, 9.6, 5.2), z, .5, stone, None, stone)
    run = z/math.tan(math.radians(SLOPE))
    stairs(-4.0-run-.7, -7.1, 0, z, 90, stone, 1.7, ochre, 'lr')
    floor(rect(-3.1, -5.9, 3.0, 4.2), z, .4, deck, metal, metal)
    for x, y in ((-4.3, -7.6), (-2.0, -7.6)):
        block(x, y, -.6, z-.3, .24, .24, frame)
    rail([(-1.6, -4.8), (-1.6, -8.0), (-4.4, -8.0)], z, ochre)
    for i in range(7):
        for q in range(2):
            box(-3.9+1.3*i, .3, z+.2+.36*q, 1.24, .5, .34, canvas, rng.uniform(-5, 5), bevel=.1)
    solid(0, .3, z+.45, 9.1, .55, .9)
    rail([(4.7, .2), (4.7, -4.7), (-1.6, -4.7)], z, ochre)
    mast(4.0, -4.2, z, 4.4, 2)
    spot('bay', 0, 4.0, FLOOR, 0)
    spot('capture', 0, -2.2, FLOOR, 0)
    spot('stock.0', 2.4, -3.4, FLOOR, 0)
    spot('stock.1', 2.4, .8, FLOOR, 0)
    spot('work.0', -2.3, -3.0, FLOOR, 270)
    spot('work.1', -2.3, 1.2, FLOOR, 270)
    spot('post.0', 1.6, -.9, z+.02, 0)
    spot('door', 1.6, -7.6, 0, 180)
    spot('door', -4.0, 8.7, 0, 0)


@piece('Ring aerial: a white ring of 12 m on a tripod, 20 m high, with a lookout on its knees', 14000)
def ringaerial():
    top = Vector((0, 0, 15.6))
    for i in range(3):
        d = dir_(120*i+60)
        f = d*4.6
        lathe(f.x, f.y, [(1.1, -1), (1.0, .5), (.6, .8)], stone, 10)
        solid(f.x, f.y, .2, 1.9, 1.9, 1.6)
        sk.tube([f+Vector((0, 0, .6)), d*2.4+Vector((0, 0, 6.6)), d*.7+Vector((0, 0, 12.4)), top], .3, shell, 9, smooth=True)
        beam(f+Vector((0, 0, .6)), d*2.4+Vector((0, 0, 6.6)), .6, .6)
        with fine():
            g = dir_(120*i+180)
            for z, r, r2 in ((3.4, 3.55, 3.0), (8.6, 1.85, 1.5)):
                bar(tuple(d*r+Vector((0, 0, z))), tuple(g*r+Vector((0, 0, z))), .08, jade, 5)
    solid(0, 0, 11, 2.2, 2.2, 8)
    # The ring leans a little; four spokes hold it, small horns sit on it.
    c = Vector((0, 0, 17.6))
    a, b = Vector((1, 0, 0)), Vector((0, math.cos(.42), math.sin(.42)))
    R = 6.2
    P = lambda t, r: c+(a*math.cos(t)+b*math.sin(t))*r
    nrm = a.cross(b)
    n = 48
    rows = [[P(math.tau*i/n, R+u)+nrm*v for i in range(n+1)] for u, v in ((.42, -.3), (.5, 0), (.42, .3), (-.3, .34), (-.42, 0), (-.3, -.34), (.42, -.3))]
    loft(rows, [shell, shell, shade, jade, jade, shade], closed=False)
    for i in range(12):
        u, v = P(math.tau*i/12, R), P(math.tau*(i+1)/12, R)
        beam(u, v, .9, .8)
    for i in range(4):
        t = math.tau*(i+.5)/4
        bar(tuple(c), tuple(P(t, R-.3)), .14, jade, 6)
    with fine():
        for i in range(16):
            t = math.tau*i/16
            bar(tuple(P(t, R+.45)), tuple(P(t, R+1.0)), .05, metal, 4)
            lathe(*P(t, R+1.1)[:2], [(.02, P(t, R+1.1).z-.16), (.16, P(t, R+1.1).z), (.02, P(t, R+1.1).z+.16)], amber if i % 4 == 0 else metal, 6)
        for i in range(8):
            t = math.tau*i/8
            bar(tuple(c+nrm*2.2), tuple(P(t, R-.2)), .025, frame, 3)
    lathe(0, 0, [(.7, 15.2), (.8, 15.8), (.5, 17.0), (.6, 17.6), (.2, 18.4), (.08, 21.4), (.02, 21.5)], frame, 10)
    lathe(0, 0, [(.02, 21.4), (.2, 21.6), (.02, 21.8)], warm, 7)
    # A lookout between its legs, and the cabinets that hum below.
    z = 4.6
    hexa = [(dir_(q).x*3.4, dir_(q).y*3.4) for q in (30, 90, 150, 210, 270, 330)]
    floor(hexa, z, .24, deck, metal, jade)
    run = z/math.tan(math.radians(SLOPE))
    stairs(0, 2.85+run, 0, z, 180, metal, 1.6, ochre, 'lr')
    p = [Vector(q) for q in hexa]
    rail([(.95, 2.94)]+[tuple(q) for q in sorted(p, key=lambda q: math.degrees(math.atan2(q.x, q.y)) % 360)]+[(-.95, 2.94)], z, ochre)
    for x, y, t, w in ((-1.0, .6, 0, 1.6), (1.0, .6, 0, 1.6)):
        box(x, y, .95, w, .9, 1.9, (shell, jade)[x > 0], t, bevel=.06, hard=True)
        with fine():
            for i in range(3):
                box(x-.4+.4*i, y+.47, 1.3, .22, .04, .3, (screen, warm, screen)[i])
    floor(rect(0, .4, 5.4, 4.0), .06, .5, pave, None, stone)
    spot('work.0', -1.0, 1.9, .06, 180)
    spot('post.0', .4, -1.6, z+.02, 180)
