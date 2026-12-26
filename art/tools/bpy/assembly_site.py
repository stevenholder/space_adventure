# Part of frontier_assembly.py: the bridge, the filter gardens, terraces, and the small things of a street.

tarmac = fk.paint('Road deck', '8b8d8a', tex='tarmac')
rock = fk.paint('Mossy rock', 'c4c0b0', tex='granite', span=5)
bank_rock = fk.paint('Bank rock', '8f877f', tex='granite', span=5)       # as dark as the planet's own cliffs
cast = fk.paint('Cast shell', 'f0eadb', .5)
green = fk.paint('Rock moss', '86a052', tex='leaves')
foam = fk.paint('White water', 'dfeeea', .5, alpha=.82)
steel = fk.paint('Gate steel', '2b7160', .55, .3, tex='plate')


def shape(line, y0, y1, c, closed=True, flip=False, ends=None, smooth=False):
    """An outline (x, z) drawn out along Y."""
    loft([[(x, y0, z) for x, z in line], [(x, y1, z) for x, z in line]], c, closed=closed, smooth=smooth, flip=flip)
    if ends:
        for y, o in ((y0, -1), (y1, 1)):
            face([(x, y, z) for x, z in line], ends, (0, o, 0))


# ---- the bridge ----------------------------------------------------------------------------------

def crossing(foot, sluices):
    l, e, low = 54., 13., -4.5
    run = (.15-low)/math.tan(math.radians(SLOPE))
    holes = [(k*(43.4+run*.56), -10.4, 1.95, run*.88) for k in sides]
    # The deck, its road, and a walkway on each side; the one towards the falls (-Y) opens for two stairs.
    cut = [turned(*h, 90) for h in holes]
    cap(rect(0, 0, 2*l, 13), 0, tarmac)
    for y in (0,):
        for x in range(-50, 51, 10):
            box(x, y, .008, 4, .16, .016, shell)
    for k in sides:
        box(0, k*6.75, .0, 2*l, .5, .34, stone, bevel=.04)
        walk_ = rect(0, k*9.95, 2*l, 5.9)
        cap(walk_, .15, pave, True, cut if k < 0 else ())
        # A white fascia with a jade line, a rail on it.
        p = [(k*12.9, .15), (k*12.9, .5), (k*13.15, .5), (k*13.45, .2), (k*13.45, -.9), (k*12.9, -1.5)]
        for a, b, c in zip(p, p[1:], (shell, shell, shell, shell, shade)):
            face([(-l, *a), (l, *a), (l, *b), (-l, *b)], c, (0, k*(1 if a[0]*k > 12.95 or b[0]*k > 12.95 else -1), .3 if a[1] == b[1] else 0),
                 uv=[(-l, a[1]), (l, a[1]), (l, b[1]), (-l, b[1])])
        box(0, k*13.47, -.35, 2*l, .04, .22, jade)
        rail([(-l, k*13.0), (l, k*13.0)], .5, ochre, .75, 3, hard=False)
        solid(0, k*13.1, .7, 2*l, .4, 1.1)
    cap(rect(0, 0, 2*l, 26), -1.2, shade, False, cut)
    for h in cut:
        loft([[(x, y, .15) for x, y in h], [(x, y, -1.2) for x, y in h]], stone, smooth=False)
    lay(rect(0, 0, 2*l, 13), -1.2, 0)
    for k in sides:
        lay(rect(0, k*9.75, 2*l, 6.5), -1.2, .15, holes if k < 0 else (), 90)
    # Three arches on two piers, narrower than the deck on the side of the lower walk.
    def under(d):
        return -13+10.4*math.sqrt(max(0, 1-(d/16.6)**2))
    y0, y1, n = -8., 12.4, 16
    for m in (-36, 0, 36):
        xs = [m-16.6*math.cos(math.pi*i/n) for i in range(n+1)]
        zs = [under(x-m) for x in xs]
        soffit = [(x, z) for x, z in zip(xs, zs)]
        shape(soffit, y0, y1, stone, closed=False, flip=False, smooth=True)
        for y, o in ((y0, -1), (y1, 1)):
            for (xa, za), (xb, zb) in zip(soffit, soffit[1:]):
                face([(xa, y, za), (xb, y, zb), (xb, y, -1.2), (xa, y, -1.2)], stone, (0, o, 0), uv=[(xa, za), (xb, zb), (xb, -1.2), (xa, -1.2)])
                q = [(m+(x-m)*.955, z-.0 if abs(x-m) > 16.5 else z-.62) for x, z in ((xa, za), (xb, zb))]
                face([(xa, y+o*.22, za), (xb, y+o*.22, zb), (q[1][0], y+o*.22, q[1][1]), (q[0][0], y+o*.22, q[0][1])], shell, (0, o, 0))
                face([(xa, y, za), (xb, y, zb), (xb, y+o*.22, zb), (xa, y+o*.22, za)], shell, (0, 0, 1))
        for i in range(0, n, 2):
            a, b = xs[i], xs[i+2]
            z = min(zs[i], zs[i+2])
            solid((a+b)/2, (y0+y1)/2, (max(z, zs[i+1]-1.2)-1.2)/2, b-a, y1-y0, abs(max(z, zs[i+1]-1.2)+1.2))
    for x in (-18, 18):
        fk.tier(x, 2.2, foot, -13, 5.6-foot*.06, 25-foot*.08, 4.4, 22.4, stone)
        fk.tier(x, 2.2, -13, -1.2, 3.4, 20.4, 2.6, 20.4, stone)
        for y in (-9.4, 13.6):
            lathe(x, y+(.6 if y < 0 else -.6), [(2.1, -13), (1.7, -9), (.2, -6.4)], stone, 12)
        box(x, -10.4, low-.75, 2.2, 5.2, .9, stone, tilt=0)
        solid(x, -10.4, low-.75, 2.2, 5.2, .9)
    for k in sides:
        block(k*(l-3.6), 2.2, foot, -1.2, 7.2, 20.4, stone)
        block(k*(l-1.2), -10.4, foot, -1.2, 2.4, 5.2, stone)
    # The lower walk, hung from the deck, a pipe along the wall, things to work on and to hide behind.
    floor(rect(0, -10.5, 2*43.4+.1+14.4, 4.7), low, .3, deck, metal, shell)
    rail([(-50.6, -12.7), (50.6, -12.7)], low, ochre, every=3)
    for x in range(-48, 49, 8):
        box(x, -12.55, (low-1.3)/2, .28, .28, -1.2-low, shell)
        solid(x, -12.55, (low-1.3)/2, .3, .3, -1.2-low)
        box(x, -10.4, -1.34, .3, 4.6, .28, frame)
        with fine():
            box(x+4, -10.4, -1.26, 2.2, .18, .06, strip)
    for z, r, c in ((low+2.45, .24, jade), (low+1.85, .16, metal)):
        bar((-42, -8.35, z), (42, -8.35, z), r, c, 8)
    for i, x in enumerate((-30, -9, 9, 30)):
        s = Set(x, -8.85, low, 180)
        s.box(0, 0, .95, 2.6, 1.0, 1.9, steel, .06)
        s.solid(0, 0, 0, 1.9, 2.6, 1.0)
        with fine():
            s.box(0, .52, 1.35, .9, .05, .5, screen)
            lathe(x, -8.9, [(.5, low+1.95), (.5, low+2.02), (.42, low+2.02)], ochre, 12)
            bar((x, -8.9, low+1.9), (x, -8.9, low+2.0), .06, metal, 5)
    cases(-20.4, -11.6, low, 6, 1.2, 1.1)
    cases(20.6, -11.7, low, -8, 1.2, 1.1, jade)
    for k, h in zip(sides, holes):
        t = 270 if k < 0 else 90
        stairs(k*43.4, -10.4, low, .15, t, metal, 1.6, ochre, 'lr')
        well(h, .15, t)
    # Sluice gates in the outer arches, on the far side, each with its two screws up to the deck.
    for m in (-36, 36) if sluices else ():
        for x in (-6.4, 0, 6.4):
            top = under(x)-.3
            h = 5.2 if x else 6.6
            box(m+x, 11.6, top-h/2, 5.4, .5, h, steel)
            solid(m+x, 11.6, top-h/2, 5.4, .5, h)
            with fine():
                for i in range(3):
                    box(m+x, 11.95, top-h*(.2+.3*i), 5.2, .3, .3, frame)
                for q in sides:
                    bar((m+x+q*1.6, 11.6, top-.2), (m+x+q*1.6, 11.6, -1), .09, metal, 6)
        for x in (-9.6, -3.2, 3.2, 9.6):
            box(m+x, 11.6, (under(x)-24)/2, .9, 1.1, under(x)+24, stone)
            solid(m+x, 11.6, (under(x)-24)/2, .9, 1.1, under(x)+24)
    # On the deck: white posts with a lamp, planters between road and walk, and two gatehouses.
    for i, x in enumerate(range(-45, 46, 18)):
        for k in sides:
            if k < 0 and abs(x) > 40:
                continue
            block(x, k*7.75, .15, 2.5, 1.1, 1.1, shell, bevel=.14)
            box(x, k*7.75, 2.1, 1.16, 1.16, .26, jade, bevel=.04)
            with fine():
                bar((x, k*7.75, 2.5), (x, k*7.75, 5.6), .09, frame, 6)
                bar((x, k*7.75, 5.5), (x, k*5.9, 5.9), .07, frame, 5)
                box(x, k*5.9, 5.8, .5, .7, .2, frame, bevel=.04)
                box(x, k*5.9, 5.68, .4, .6, .06, warm)
    for x in (-36, -18, 0, 18, 36):
        for k in sides:
            if k < 0 and abs(x) > 40:
                continue
            bed_(x, k*7.8, .15, 5, 1.2, 0, ('lupin', 'bough')[(x//18+(k > 0)) % 2])
    for k in sides:
        hut = round_rect(k*48.6, 10.5, 4.6, 4.0, 1.2, 1.2)
        way_ = Opening(k*48.6-k*2.3, 10.4, 1.5, .15, 2.65)
        wall(hut, .15, 3.4, .3, shell, plaster, [way_]+ribbon(hut, 1.25, 2.6, [way_], 'open'), glass, frame)
        cap(grow(hut, -.02), 3.4, moss)
        cap(hut, 3.1, ceil, False)
        lip(hut, 3.4, .4, .4)
        lay(hut, 3.1, 3.6)
        console(k*49.4, 10.6, .15, 90*k, 1.8)
        with fine():
            box(k*48.4, 10.5, 3.05, 1.4, .3, .06, strip)
        plaque(k*48.6, 12.5, 2.1, .0001) if False else None
        spot('post.%d' % (k > 0), k*47.6, 10.0, .15, -90*k % 360)
    for i, x in enumerate((-30, 30)):
        spot('work.%d' % i, x, -10.6, low, 0)
    spot('capture', 0, -9.8, .15, 0)


def lean(fall):
    """Lower the piece towards +X by fall per metre: its road goes downhill. Posts and walls stay upright."""
    for bm in [fk.sk.bm, *fk._marks.values()]:
        for v in bm.verts:
            v.co.z -= fall*v.co.x
    a = math.atan(fall)/2
    for s in fk._solids:
        s['center'][1] = round(s['center'][1]+fall*s['center'][0], 4)       # the game's X is our -X
        if s['half'][0] > 1 and s['quat'][3] == 1:
            s['quat'] = [0., 0., round(math.sin(a), 6), round(math.cos(a), 6)]
    for p in fk._points:
        p['pos'][1] = round(p['pos'][1]+fall*p['pos'][0], 3)


@piece('Intake bridge: 108 m of road and walkways over the river on three arches, with a service walk below', 30000)
def bridge(): crossing(-24, True)


@piece('The same bridge on piers of 40 m, for a gorge', 30000)
def bridge_tall():
    crossing(-40, False)
    # The bank to the east lies further back: a slab over to it.
    a, b = 54, 58.2
    m, w = (a+b)/2, b-a
    cap(rect(m, 0, w, 13), 0, tarmac)
    lay(rect(m, 0, w, 13), -1.2, 0)
    for k in sides:
        cap(rect(m, k*9.95, w, 5.9), .15, pave)
        lay(rect(m, k*9.75, w, 6.5), -1.2, .15)
        box(m, k*6.75, .0, w, .5, .34, stone, bevel=.04)
        box(m, k*13.1, -.4, w, .5, 1.8, shell, bevel=.05)
        rail([(a, k*13.0), (b, k*13.0)], .5, ochre, .75, 3, hard=False)
        solid(m, k*13.1, .7, w, .4, 1.1)
    d = math.radians(5.7)                                         # and the road's end dips into the ground
    c = Vector((b, 0, 0))+Vector((math.cos(d), 0, -math.sin(d)))*2.4+Vector((-math.sin(d), 0, -math.cos(d)))*.4
    box(c.x, 0, c.z, 4.8, 13, .8, tarmac, roll=5.7, hard=True)
    face([(b, -13, .15), (b, 13, .15), (b, 13, -2.4), (b, -13, -2.4)], stone, (1, 0, 0))
    cap(rect(m, 0, w, 26), -1.2, shade, False)
    lean(1.01/108)


def bed_(x, y, z, w, d, turn=0., kind='bough', high=.75, every=.62):
    """A long planter with a coping: low cover."""
    s = Set(x, y, z, turn)
    s.box(0, 0, high/2, w, d, high, shell, .07)
    s.box(0, 0, high+.01, w-.3, d-.3, .06, soil)
    s.solid(0, 0, 0, high+.05, w, d)
    n = max(2, round((w-.4)/every))
    for i in range(n):
        p = s.at(-(w-.5)/2+(w-.5)*(i+.5)/n, rng.uniform(-.12, .12)*d)
        k = kind if rng.random() < .75 else ('fern', 'bough', 'lupin')[i % 3]
        plant(p.x, p.y, z+high-.02, d*.45, k, 2, {'lupin': 1.1, 'fern': .8, 'reed': 1.5}.get(k, 1.0)*rng.uniform(.85, 1.15))


# ---- the filter gardens --------------------------------------------------------------------------

@piece('Clarifier basin: a round pool with a sweeping arm and a walk to its middle', 6000)
def basin():
    r = 9.5
    rim = round_(0, 0, r, 36)
    wall(rim, -1.2, 1.0, .5, shell, stone, hard=False)
    wall(rim, .1, 1.0, .5, shell, stone)
    skirt(rim, [(0, .7), (.28, .78), (.28, 1.06), (-.62, 1.06), (-.62, .7)], shell)
    skirt(rim, [(.03, .3), (.03, .5)], jade)
    cap(round_(0, 0, r-.45, 36), .78, water)
    cap(round_(0, 0, r-.45, 36), -.5, slate)
    # Radial weirs just above the water, and the drum in the middle.
    spin(0, 0, [(6.3, .3), (6.3, .92), (6.1, .92), (6.1, .3)], shell, 32)
    lathe(0, 0, [(1.7, -.5), (1.7, 1.3), (1.5, 1.5)], shell, 16, hard=True)
    lathe(0, 0, [(.8, 1.5), (.8, 2.5), (.3, 2.8)], jade, 12, hard=True)
    # The walk: a grating from the rim to the drum, and the arm that turns, opposite.
    floor(rect(0, 5.6, 1.7, 8.2), 1.42, .16, deck, metal, metal)
    for k in sides:
        rail([(k*.85, 9.9), (k*.85, 1.7)], 1.42, ochre)
    stairs(0, 9.7+1.42/math.tan(math.radians(SLOPE)), 0, 1.42, 180, stone, 1.7, ochre, '', True)
    with fk.moving('swing', 'z', 0, 0, 0, 70), fine():     # to and fro: the walk is in the way of a full turn
        for a in (205, 335):
            t = math.radians(a)
            p, q = Vector((1.*math.cos(t), 1.*math.sin(t), 2.1)), Vector((7.5*math.cos(t), 7.5*math.sin(t), 1.5))
            bar(tuple(p), tuple(q), .1, ochre, 5)
            bar(tuple(p-Vector((0, 0, .75))), tuple(q-Vector((0, 0, .1))), .07, frame, 5)
            for i in range(1, 6):
                m = p.lerp(q, i/6)
                bar(tuple(m), (m.x, m.y, .75), .04, frame, 4)
    with fine():
        for a in (30, 75, 128, 175, 250, 292):
            x, y, _ = polar(0, 0, 8.1, a)
            plant(x, y, .55, .5, 'reed', 2, 1.4)
    spot('work.0', 0, 3.4, 1.42, 0)


@piece('Reed bed: a curved pool that cleans water, with a coping to sit on', 3000)
def pool():
    line = along(bezier((-10, -2.4), (-4, -4), (3, 4.2), (10, 2.2), 9), 7.6)
    skirt(line, [(.0, -.8), (0, .42), (.12, .5), (-.42, .5), (-.42, -.3)], [stone, shell, shell, shell])
    cap(grow(line, -.4), .28, water)
    ring = grow(line, -.2)
    for a, b in zip(ring, ring[1:]+ring[:1]):
        m = ((a[0]+b[0])/2, (a[1]+b[1])/2)
        solid(*m, 0, math.dist(a, b)+.1, .45, 1.0, math.degrees(math.atan2(b[1]-a[1], -(b[0]-a[0]))))
    lay(grow(line, -.4), -.9, -.2)
    inner = grow(line, -1.2)
    n = round(length(inner)/1.25)
    for i in range(n):
        if rng.random() < .8:
            x, y = at(inner, length(inner)*(i+rng.random()*.5)/n)
            plant(x, y, .1, rng.uniform(.45, .65), 'reed' if rng.random() < .7 else 'fern', 2, rng.uniform(1.1, 2.0))
    for x, y in ((-6, -2), (0, .2), (5.4, 1.8)):
        lathe(x, y, [(.5, -.3), (.5, .4), (.32, .46)], stone, 9)


def tiers(w, gap=None):
    """Two walls with a planted bed between and a walk on top: hides a slope of 4 m in 6.6 m."""
    halves = [(-w/2, w/2)] if gap is None else [(-w/2, -gap/2), (gap/2, w/2)]
    for a, b in halves:
        m, l = (a+b)/2, b-a
        block(m, -.2, -1.6, 2.0, l, .4, stone)
        box(m, -.18, 1.96, l, .56, .2, shell, bevel=.05)
        box(m, -1.5, .3, l, 2.3, 3.4, soil)
        solid(m, -1.5, .2, l, 2.3, 3.5)
        block(m, -2.8, -.6, 4.05, l, .4, stone)
        box(m, -2.62, 3.7, l, .5, .5, shell, bevel=.05)
        box(m, -2.35, 3.35, l, .05, .12, jade)
        n = max(2, round(l/1.0))
        for i in range(n):
            x = a+l*(i+.5)/n
            k = ('bough', 'fern', 'lupin', 'bough', 'ivy')[rng.randrange(5)]
            if k == 'ivy':
                card((x, .07, .55), (0, 0, 1.5), (-1.3, 0, 0), 'ivy', sprig, lit=(0, 1, .6), flat=True)
                k = 'fern'
            plant(x, -1.45+rng.uniform(-.5, .5), 1.95, rng.uniform(.6, .85), k, 2, rng.uniform(.9, 1.5))


@piece('Planted terrace: 12 m of wall in two steps for a rise of 4 m, with a walk and a rail on top', 3000)
def terrace():
    tiers(12)
    floor(rect(0, -4.75, 12, 3.7), 4.05, 1.4, pave, None, stone)
    rail([(-6, -2.95), (6, -2.95)], 4.05, ochre)


@piece('Steps up a planted terrace, 4 m, with a landing half way', 3000)
def steps():
    tiers(12, 4.6)
    run = 2/math.tan(math.radians(32))
    for z, y in ((.02, 1.6), (2.02, 1.6-run-1.7)):
        stairs(0, y, z, z+2.02, 180, pave, 4.2, None, '', True, slope=32)
    y = 1.6-run
    block(0, y-.85, -1.5, 2.04, 4.4, 1.74, pave)
    floor(rect(0, -5.9, 12, 1.4), 4.05, 1.4, pave, None, stone)
    for k in sides:
        block(k*4.15, -4.1, -.6, 4.05, 3.7, 2.4, pave)
        rail([(k*2.35, 1.6, .02), (k*2.35, y, 2.04), (k*2.35, y-1.7, 2.04), (k*2.35, 1.6-2*run-1.7, 4.05)], 0, ochre)
        rail([(k*2.4, -2.95), (k*6, -2.95)], 4.05, ochre)
        block(k*2.35, 1.75, -.8, 1.3, .5, .5, shell, bevel=.06)
        with fine():
            box(k*2.35, 1.75, 1.38, .3, .3, .16, warm)


@piece('Cascade: water that runs down a terrace of 4 m over three sills into a trough', 3000)
def cascade():
    tiers(12, 6.4)
    floor(rect(0, -5.9, 12, 1.4), 4.05, 1.4, pave, None, stone)
    for k in sides:
        floor(rect(k*4.6, -4.1, 2.8, 2.3), 4.05, 1.4, pave, None, stone)
        rail([(k*3.2, -2.95), (k*6, -2.95)], 4.05, ochre)
        block(k*3.35, -1.6, -1.2, 4.1, .4, 7.2, shell)
    rail([(-3.2, -5.2), (3.2, -5.2)], 4.05, ochre)
    for i, (y0_, y1_, z) in enumerate(((-5.2, -3.4, 3.7), (-3.4, -1.6, 2.5), (-1.6, .2, 1.3), (.2, 2.0, .3))):
        block(0, (y0_+y1_)/2, -1.4, z-.12, 6.4, y1_-y0_, stone)
        box(0, y1_-.12, z+.0, 6.3, .24, .22, shell)
        face([(-3.1, y0_, z+.08), (3.1, y0_, z+.08), (3.1, y1_, z+.08), (-3.1, y1_, z+.08)], water, (0, 0, 1))
        if i < 3:
            lo = (2.5, 1.3, .3)[i]
            face([(-3.0, y1_+.02, z+.1), (3.0, y1_+.02, z+.1), (3.0, y1_+.3, lo+.1), (-3.0, y1_+.3, lo+.1)], foam, (0, 1, .2))
            face([(-3.0, y1_+.28, lo+.11), (3.0, y1_+.28, lo+.11), (3.0, y1_+.75, lo+.11), (-3.0, y1_+.75, lo+.11)], foam, (0, 0, 1))
    block(0, 2.15, -.8, .62, 6.7, .35, shell)
    for x in (-2.4, 2.5):
        plant(x, 1.2, .2, .5, 'reed', 2, 1.4)


@piece('Garden house: a small glasshouse with a work bench, open at both ends', 5000)
def glasshouse():
    w, d = 4.4, 6.
    floor(rect(0, 0, 2*w, 2*d), FLOOR, .9, slate, None, stone)
    for k in sides:
        line = [(w, -d), (w, d)] if k > 0 else [(-w, d), (-w, -d)]
        wall(line, FLOOR, 1.1, .3, shell, plaster, closed=False)
        wall([(k*w, k*-d), (k*w, k*d)], 1.1, 2.6, .1, glass, glass, closed=False) if False else None
        face([(k*(w-.12), -d, 1.1), (k*(w-.12), d, 1.1), (k*(w-.12), d, 2.6), (k*(w-.12), -d, 2.6)], glass, (k, 0, 0))
        solid(k*(w-.12), 0, 1.85, .12, 2*d, 1.5)
    barrel(0, -d, d, w-.1, 2.6, glass, .72, 10)
    for i, y in enumerate((-d+.15, -d/2, 0, d/2, d-.15)):
        end = i in (0, 4)
        arch(0, y, w, 2.6, .34 if end else .16, .4 if end else .16, shell if end else frame, .72, 10, 2.5)
    for o in sides:
        fan(0, o*(d-.1), w-.2, 2.6, glass, .72, 10, o)
        for k in sides:
            face([(k*.95, o*(d-.1), FLOOR), (k*(w-.2), o*(d-.1), FLOOR), (k*(w-.2), o*(d-.1), 2.6), (k*.95, o*(d-.1), 2.6)], glass, (0, o, 0))
            solid(k*(w+.95)/2, o*(d-.1), 1.35, w-.95, .12, 2.5)
            box(k*.95, o*(d-.1), 1.35, .12, .2, 2.55, frame)
        box(0, o*(d-.1), 2.62, 2*w-.2, .2, .14, jade)
        solid(0, o*(d-.1), 4, 2*w-1, .12, 2.6)
        spot('door', 0, o*d, 0, 0 if o > 0 else 180)
    rack(-3.3, -2.8, FLOOR, 3.4, 90, 2.1)
    counter(3.4, -2.6, FLOOR, 3.6, 270)
    for x, y in ((-3.1, 2.6), (3.1, 2.4)):
        bed_(x, y, FLOOR, 3.6, 1.3, 90, 'salad' if x < 0 else 'fern', .8, .6)
    with fine():
        for k in sides:
            bar((k*1.6, -d+.4, 5), (k*1.6, d-.4, 5), .06, cool, 5)
    spot('work.0', 2.1, -2.6, FLOOR, 90)


# ---- small things --------------------------------------------------------------------------------

@piece('Street lamp, 4.8 m, with honey light', 800)
def lamp():
    lathe(0, 0, [(.26, -.4), (.26, .5), (.16, .62), (.09, .7), (.075, 3.6)], cast, 10, hard=False)
    solid(0, 0, 1.6, .3, .3, 4)
    pts = [(0, 0, 3.5), (0, .02, 4.2), (0, .3, 4.65), (0, .85, 4.75)]
    sk.tube(pts, .075, frame, 6, smooth=True)
    lathe(0, .85, [(.1, 4.75), (.42, 4.66), (.46, 4.56), (.38, 4.5)], jade, 12)
    lathe(0, .85, [(.36, 4.5), (.3, 4.36), (.1, 4.3)], warm, 12)
    box(0, .1, 2.6, .1, .06, .5, jade)


@piece('Bollard light for a path', 300)
def bollard():
    lathe(0, 0, [(.15, -.3), (.15, .78), (.13, .82)], cast, 8)
    lathe(0, 0, [(.12, .82), (.12, .96)], warm, 8)
    lathe(0, 0, [(.17, .96), (.15, 1.05), (0, 1.08)], jade, 8)
    solid(0, 0, .4, .3, .3, 1.3)


@piece('Bench with a planted back', 700)
def bench():
    bed_(0, -.5, 0, 3, .8, 0, 'fern', .8, .7)
    for x in (-1.1, 1.1):
        box(x, .2, .2, .35, .5, .5, shell, bevel=.04)
    with fine():
        for i in range(4):
            box(0, .02+.14*i, .47, 2.9, .11, .06, wood)
    solid(0, .2, .2, 2.9, .6, .6)


@piece('Round planter with a seat round it', 1500)
def planter():
    lathe(0, 0, [(2.3, -.4), (2.3, .1), (2.05, .12), (2.05, .8), (1.85, .85), (1.8, .7)], shell, 20)
    spin(0, 0, [(2.05, .4), (2.6, .42), (2.6, .5), (2.05, .5)], wood, 20)
    cap(round_(0, 0, 1.85, 16), .74, soil)
    for i in range(6):
        x, y, t = polar(0, 0, 2.35, 60*i)
        box(x, y, .2, .12, .4, .42, frame, t)
    fk.disc_solid(0, 0, 2.1, -.4, .85, 10)
    fk.disc_solid(0, 0, 2.6, -.2, .5, 10)
    for i in range(15):
        a, r = 2.4*i, 1.5*math.sqrt((i+.5)/15)
        plant(r*math.cos(a), r*math.sin(a), .7, .6, ('lupin', 'bough', 'fern')[i % 3], 2, rng.uniform(.9, 1.4))


@piece('Green island: a curved bed 15 m long, planted full, with a coping to sit on', 3000)
def island():
    # Its middle is 64 m from the middle of the square, which is towards +Y.
    line = crescent(0, 64, 61.9, 66.1, 270-6.7, 270+6.7, True, True, 2.2)
    skirt(line, [(0, -.4), (0, .4), (.1, .48), (-.45, .48), (-.45, .36)], [shell, shell, shell, shell], smooth=False)
    skirt(line, [(.02, .12), (.02, .2)], jade)
    cap(grow(line, -.4), .38, green)
    lay(line, -.4, .46)
    for i in range(400):
        x, y = rng.uniform(-8.5, 8.5), rng.uniform(-3, 3)
        if inside(grow(line, -.85), x, y) and all(math.hypot(x-a, y-b) > .72 for a, b in spots_):
            spots_.append((x, y))
            c = abs(x) < 1.1
            k = 'fern' if c else ('bough', 'lupin', 'fern', 'bough', 'lupin')[len(spots_) % 5]
            plant(x, y, .36, rng.uniform(.45, .7), k, 2, {'bough': 1.1, 'lupin': 1.2, 'fern': .8}[k]*rng.uniform(.8, 1.2))
    spots_.clear()


spots_ = []


@piece('Straight planter, 4 m: low cover', 600)
def bed(): bed_(0, 0, 0, 4, 1.3, 0, 'lupin')


@piece('White garden wall, 4 m: low cover', 300)
def low_wall():
    block(0, 0, -.6, 1.05, 4, .45, shell, bevel=.06)
    box(0, 0, 1.08, 4.0, .6, .12, stone, bevel=.03)
    box(0, .235, .7, 3.9, .02, .12, jade)


@piece('Railing, 4 m', 400)
def railing(): rail([(-2, 0), (2, 0)], 0, ochre)


@piece('Edge of a road: 8 m of kerb with a rail', 900)
def road_edge():
    block(0, 0, -.5, .3, 8, .5, stone)
    for x in range(-3, 4, 2):
        box(x, 0, .55, .14, .2, .7, frame)
    box(0, .04, .78, 8, .1, .3, ochre, bevel=.03)
    with fine():
        for x in (-3.9, 3.9):
            box(x, .1, .78, .1, .04, .18, warm)
    solid(0, 0, .6, 8, .3, .8)


@piece('Walkway on trestles, 8 m of grating with rails, 1.2 m up', 1200)
def walkway():
    floor(rect(0, 0, 8, 2.6), 1.2, .18, deck, metal, shell)
    for k in sides:
        rail([(-4, k*1.25), (4, k*1.25)], 1.2, ochre)
        for x in (-3, 3):
            bar((x, k*1.1, -1), (x, k*.9, 1.1), .1, shell, 6)
    for x in (-3, 3):
        solid(x, 0, .1, .3, 2.2, 2.)


@piece('Market stall under canvas', 2500)
def stall():
    # A counter with crops and boxes, a cloth roof on four poles that hangs over it.
    w, d = 2.8, 2.2
    tops = {}
    for x in sides:
        for y in sides:
            h = 2.7 if y > 0 else 3.4
            bar((x*w, y*d, -.3), (x*w, y*d, h), .07, wood, 6)
            solid(x*w, y*d, 1.4, .18, .18, 3)
    n, m = 8, 6
    def cloth(i, j):
        u, v = 2*i/n-1, 2*j/m-1
        z = 3.05-.35*v-.28*(1-u*u)*(1-v*v)+.18*abs(u)**3
        return (u*(w+.5), v*(d+.6), z)
    for up in (1, -1):
        rows = [[(x, y, z+.02*up) for x, y, z in (cloth(i, j) for i in range(n+1))] for j in range(m+1)]
        loft(rows, canvas, closed=False, flip=up < 0)
    hang = [cloth(i, m) for i in range(n+1)]
    for o in sides:
        for (x0, y0, z0), (x1, y1, z1) in zip(hang, hang[1:]):
            face([(x0, y0+.01*o, z0), (x1, y1+.01*o, z1), ((x0+x1)/2, y0+.06+.01*o, (z0+z1)/2-.42)], (jade, canvas)[round(x0*2) % 2], (0, o, 0))
    s = Set(0, 1.4, 0, 0)
    with fine():
        s.box(0, 0, .45, 4.8, .8, .9, wood)
        s.box(0, 0, .95, 5, 1, .08, wood)
        for i in range(6):
            s.box(-2+.8*i, .02, 1.08, .66, .7, .2, (wood, shell, jade)[i % 3])
            p = s.at(-2+.8*i, .02)
            plant(p.x, p.y, 1.1, .3, ('salad', 'lupin', 'fern')[i % 3], 2, .45)
        for x in (-1.6, 1.4):
            bar((x, 0, 3.), (x, 0, 2.55), .02, frame, 3)
            lathe(x, 0, [(.12, 2.3), (.15, 2.42), (.08, 2.56)], warm, 8)
    s.solid(0, 0, 0, 1.1, 5, 1)
    cases(-1.9, -1.2, 0, 8, 1.1, 1.1, jade)
    cases(1.8, -1.3, 0, -10, 1.1, .8)
    spot('work.0', 0, .2, 0, 0)


@piece('Market canopy: a great sail on leaning masts with tables under it', 3000)
def canopy():
    n = 12
    r = 6.4
    def cloth(q, i):
        a = math.tau*i/n
        k = math.cos(2*a)
        rr = r*q*(1-.12*(1-abs(k)))
        return (rr*math.cos(a), rr*math.sin(a), 5.4-2.2*q**.8+.9*q*q*k)
    rings = [[cloth(q, i) for i in range(n)] for q in (1, .75, .5, .25, .04)]
    loft(rings, canvas)
    loft([[(x, y, z-.03) for x, y, z in ring] for ring in rings], canvas, flip=True)
    bar((0, 0, -.4), (0, 0, 5.6), .12, wood, 8)
    solid(0, 0, 2.6, .3, .3, 6)
    for i in range(0, n, 3):
        x, y, z = cloth(1, i)
        bar((x*1.12, y*1.12, -.4), (x, y, z+.1), .08, wood, 6)
        solid(x*1.08, y*1.08, 1.3, .2, .2, 3)
        with fine():
            m = cloth(.62, i)
            bar((m[0], m[1], m[2]), (m[0], m[1], m[2]-.7), .015, frame, 3)
            lathe(m[0], m[1], [(.13, m[2]-1.0), (.17, m[2]-.86), (.08, m[2]-.7)], warm, 8)
    for a in (45, 135, 225, 315):
        x, y, t = polar(0, 0, 3.1, a)
        s = Set(x, y, 0, t)
        with fine():
            s.box(0, 0, .72, 1.9, .9, .08, wood)
            for k in sides:
                s.box(k*.7, 0, .35, .12, .6, .7, frame)
                s.box(0, k*.85, .44, 1.8, .36, .07, wood)
                for q in sides:
                    s.box(q*.7, k*.85, .2, .1, .3, .42, frame)
            s.box(.3, .1, .82, .3, .2, .12, (jade, shell)[a % 2])
        s.solid(0, 0, 0, .76, 1.9, 2.0)


@piece('Checkpoint for a road of 13 m: a booth at the side, raised arms at both, nothing in the lanes', 4000)
def checkpoint():
    X = 6.0                                              # trucks keep right and fill the road to 3.3 m from its middle
    isle = round_rect(X, 0, 2.6, 9, 1.2, 1)
    skirt(isle, [(0, -.5), (0, .25)], stone)
    cap(isle, .25, pave)
    lay(isle, -.5, .25)
    hut = round_rect(X, -1.2, 2.5, 3.6, .45, 1)       # tight corners: a flat front as wide as its door
    way_ = Opening(X, 1, 1.45, .25, 2.75)
    wall(hut, .25, 3.3, .25, shell, plaster, [way_]+ribbon(hut, 1.3, 2.6, [way_], 'open'), glass, frame)
    lip(hut, 3.3, .3, .5)
    cap(grow(hut, -.02), 3.32, moss)
    cap(hut, 3.05, ceil, False)
    lay(hut, 3.05, 3.5)
    for k in sides:
        x, z = k*4.95, .25 if k > 0 else -.3
        block(x, 2.6, z, 1.25, .5, .5, jade, bevel=.05)
        bar((x, 2.6, 1.1), (x+k*.5, 2.6, 6.6), .09, shell, 6)
        for i in range(3):
            a = (.3+.25*i)
            bar((x+k*.5*a, 2.6, 1.1+5.5*a), (x+k*.5*(a+.1), 2.6, 1.1+5.5*(a+.1)), .11, ochre, 6)
        # Walls beside the road that a truck passes and a rifle does not.
        block(k*8.1, 0, -.6, 1.9, 1.0, 5, shell, bevel=.1)
        box(k*8.1, 0, 1.96, 1.1, 5.1, .14, jade)
        block(k*8.1, 3.4, -.6, 1.1, 1.0, 1.6, stone, bevel=.05)
        with mark('flag'):
            face([(k*8.1, -1.6, 5.4), (k*8.1, .4, 5.3), (k*8.1, .4, 4.1), (k*8.1, -1.6, 4.2)], jade, (1, 0, 0))
            face([(k*8.12, -1.6, 5.4), (k*8.12, .4, 5.3), (k*8.12, .4, 4.1), (k*8.12, -1.6, 4.2)], jade, (-1, 0, 0))
        bar((k*8.1, -1.65, 1.9), (k*8.1, -1.65, 5.6), .06, metal, 6)
    block(-5.6, -1.2, -.6, 1.05, .5, 3.4, stone, bevel=.06)      # low cover across the road from the booth
    with fine():
        box(X, -1.2, 2.98, .9, 1.6, .06, strip)
        for y in (-3, -1, 1, 3):                                 # studs in the road's middle: flush
            box(0, y, .02, .3, .3, .04, warm)
    spot('post.0', X, -.9, .25, 0)
    spot('post.1', -6.7, 3.2, 0, 0)


@piece('Sign post with the plaque of the owner', 500)
def sign():
    block(0, 0, -.5, .5, 1.6, .7, stone, bevel=.05)
    block(0, 0, .5, 3.3, 1.3, .34, cast, bevel=.08)
    box(0, 0, 3.36, 1.36, .4, .14, jade)
    for o in sides:
        with mark('plaque'):
            box(0, o*.18, 2.5, 1.0, .03, 1.0, jade)
            moon(0, o*.21, 2.5, .24, 0 if o > 0 else 180)
        with fine():
            for i in range(3):
                box(0, o*.18, 1.5-.28*i, .9-.2*(i % 2), .02, .09, warm)


@piece('Water tank, 8 m high, with a ladder walk round it', 4000)
def tank():
    lathe(0, 0, [(4.5, -1.2), (4.5, .3), (4.1, .4)], stone, 24)
    spin(0, 0, [(4, .3), (4, 6.6), (3.6, 7.4), (2.4, 8.0), (.05, 8.2)], shell, 24)
    for z in (1.6, 3.4, 5.2):
        spin(0, 0, [(4, z), (4.1, z), (4.1, z+.24), (4, z+.24)], frame, 24)
    spin(0, 0, [(4.03, 5.5), (4.03, 6.3)], jade, 24)
    fk.disc_solid(0, 0, 4.1, -1.2, 7.6, 12)
    ring = round_(0, 0, 4.9, 16)
    loft([[(x, y, 6.6) for x, y in round_(0, 0, 4, 16)], [(x, y, 6.6) for x, y in ring]], deck, smooth=False, flip=True)
    rail([*ring, ring[0]], 6.6, ochre, hard=False)
    with fine():
        for k in sides:
            bar((k*.3, 5, .1), (k*.3, 4.95, 7.6), .04, ochre, 4)
        for i in range(20):
            bar((-.3, 5, .4+.33*i), (.3, 5, .4+.33*i), .03, ochre, 4)
    pipe([(0, -3.9, 1.2), (0, -5.2, 1.2), (0, -5.2, -.4)], .3, jade, 8)
    plaque(0, 4.05, 4.4, .0001) if False else None


@piece('Gas sphere on legs', 4000)
def tank_ball():
    z, r = 5., 3.4
    lathe(0, 0, [(r*math.sin(math.radians(a)), z-r*math.cos(math.radians(a))) for a in range(0, 181, 15)], shell, 20)
    spin(0, 0, [(r+.05, z-.4), (r+.05, z+.4)], jade, 20)
    fk.disc_solid(0, 0, 2.9, z-2.6, z+2.6, 8)
    for i in range(8):
        x, y, _ = polar(0, 0, r+.05, 45*i)
        bar((x, y, -.8), (x*.98, y*.98, z), .15, metal, 7)
        a, b, _ = polar(0, 0, r+.05, 45*i+45)
        with fine():
            bar((x, y, .6), (a, b, 3.4), .04, frame, 4)
        solid(x, y, 2, .32, .32, 5.4)
    floor(rect(0, 0, 1.6, 1.6), z+r+.12, .1, deck, metal, metal, hard=False)
    rail([(-.8, -.8), (.8, -.8), (.8, .8), (-.8, .8), (-.8, -.8)], z+r+.12, ochre, hard=False)
    pipe([(0, 0, z-r+.1), (0, 0, .7), (0, 5, .7)], .22, jade, 8)


@piece('Main water pipe on saddles, 8 m: low cover', 500)
def pipe_run():
    for x in (-3, 3):
        block(x, 0, -.6, .5, .6, 1.3, stone)
    for x0, x1, c in ((-4, -.15, jade), (-.15, .15, frame), (.15, 4, jade)):
        sk.tube([(x0, 0, .85), (x1, 0, .85)], .52 if c == jade else .62, c, 12, smooth=True)
    solid(0, 0, .75, 8, 1.0, 1.15)


@piece('Cargo cart with cases', 1500)
def cart():
    box(0, 0, .55, 1.7, 3.2, .18, frame, bevel=.03)
    for x in sides:
        for y in (-1.1, 1.1):
            sk.tube([(x*.72, y, .34), (x*.95, y, .34)], .33, frame, 12)
            sk.tube([(x*.95, y, .34), (x*.97, y, .34)], .18, shell, 10)
    box(0, -.75, 1.05, 1.5, 1.4, .8, shell, bevel=.08)
    box(0, .8, .95, 1.4, 1.3, .6, jade, bevel=.08)
    box(0, .8, 1.4, 1.2, 1.1, .3, shell, bevel=.06)
    bar((0, 1.6, .55), (0, 2.5, .8), .05, ochre, 5)
    solid(0, 0, .75, 1.8, 3.3, 1.5)


@piece('Landing pad: a jade deck in a white ring with the mark', 2500)
def pad():
    n = 40
    lathe(0, 0, [(11.6, -.9), (11.6, .02), (11.2, .12)], stone, n)
    for r0, r1, c in ((0, 8.4, slate), (8.4, 8.9, warm), (8.9, 10.2, jade), (10.2, 11.2, shell)):
        if r0 == 0:
            cap(round_(0, 0, r1, n), .121, c)
        else:
            loft([[(x, y, .121) for x, y in round_(0, 0, r1, n)], [(x, y, .121) for x, y in round_(0, 0, r0, n)]], c if c != warm else ochre, smooth=False)
    o = Vector((0, 0, .13))
    for i in range(28):
        a, b = math.tau*i/28, math.tau*(i+1)/28
        face([o+Vector((q*math.cos(t), q*math.sin(t), 0)) for q, t in ((4.2, a), (5.4, a), (5.4, b), (4.2, b))], shell, (0, 0, 1))
    face([o+Vector((1.9*math.cos(math.tau*i/16), 1.9*math.sin(math.tau*i/16), 0)) for i in range(16)], shell, (0, 0, 1))
    fk.disc_solid(0, 0, 11.4, -.9, .12, 12)
    with fine():
        for i in range(12):
            x, y, t = polar(0, 0, 10.7, 30*i)
            box(x, y, .16, .5, .22, .08, warm, t)


@piece('A quarter of the paved square, 92 m deep: pale stone in rings and jade lines', 2500)
def square():
    # The middle of the square is at (46, -46) from this piece: turned four times it makes the whole.
    cx, cy = 46, -46
    def bow(r, a0=90, a1=180, m=30):
        return [(cx+r*math.cos(math.radians(a0+(a1-a0)*i/m)), cy+r*math.sin(math.radians(a0+(a1-a0)*i/m))) for i in range(m+1)]
    z = .06
    rings = [(0, 9, pave), (9, 9.7, jade), (9.7, 27, pave), (27, 28, stone), (28, 52, slate), (52, 53, jade), (53, 74, pave), (74, 75, stone), (75, 92, pave)]
    for r0, r1, c in rings:
        if r0 == 0:
            cap([(cx, cy)]+bow(r1), z, c)
        else:
            loft([[(x, y, z) for x, y in bow(r1)], [(x, y, z) for x, y in bow(r0)]], c, closed=False, smooth=False)
    for a in (105, 120, 135, 150, 165):
        t = math.radians(a)
        d, s = Vector((math.cos(t), math.sin(t))), Vector((-math.sin(t), math.cos(t)))*.2
        o = Vector((cx, cy))
        for r0, r1 in ((9.7, 27), (28, 52), (53, 74), (75, 92)):
            face([(*(o+d*r+s*k), z+.006) for r, k in ((r0, -1), (r1, -1), (r1, 1), (r0, 1))], stone if (a-105) % 30 else shell, (0, 0, 1))
    edge = bow(92)
    loft([[(x, y, -1) for x, y in edge], [(x, y, z) for x, y in edge]], stone, closed=False, smooth=False, flip=False)
    lay([(cx, cy)]+edge, -1, z, ease=1.4)


# ---- rock ----------------------------------------------------------------------------------------

def crusted(bm, base, covers, near=.2):
    """A rock (triangles) into the piece: smooth but for its real edges, with moss or lichen that ends in a line
    of its own and not along the triangles. covers: (finish, value(place, normal)): over 0 it grows, the first wins."""
    bm.normal_update()
    at = [(v.co.copy(), v.normal.copy()) for v in bm.verts]
    tris, half = [tuple(v.index for v in f.verts) for f in bm.faces], {}

    def between(i, j, t=.5):
        k = (min(i, j), max(i, j), round(t if i < j else 1-t, 3))
        if k not in half:
            half[k] = len(at)
            at.append((at[i][0].lerp(at[j][0], t), at[i][1].lerp(at[j][1], t).normalized()))
        return half[k]
    done_ = []
    for color, value in covers:
        rest, known = [], {}

        def worth(i):
            if i not in known:
                known[i] = value(*at[i])
            return known[i]

        def split(t, deep):
            long = max((at[a][0]-at[b][0]).length for a, b in zip(t, t[1:]+t[:1]))
            v = [worth(i) for i in t]
            if deep and long > near*2 and (min(v) < 0 < max(v) or min(map(abs, v)) < long*.12):
                a, b, c = t
                ab, bc, ca = between(a, b), between(b, c), between(c, a)
                for q in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)):
                    split(q, deep-1)
                return
            up = [x > 0 for x in v]
            if all(up) or not any(up):
                (done_ if up[0] else rest).append((color, t) if up[0] else t)
                return
            k = next(i for i in range(3) if up.count(up[i]) == 1)              # the corner that is alone
            a, b, c = t[k], t[(k+1) % 3], t[(k+2) % 3]
            p = between(a, b, min(.95, max(.05, worth(a)/(worth(a)-worth(b)))))
            q = between(a, c, min(.95, max(.05, worth(a)/(worth(a)-worth(c)))))
            for r in ((a, p, q),):
                (done_ if up[k] else rest).append((color, r) if up[k] else r)
            for r in ((p, b, c), (p, c, q)):
                (rest if up[k] else done_).append(r if up[k] else (color, r))
        for t in tris:
            split(t, 1 if len(bm.faces) > 600 else 2)
        tris = rest
    corner = {}
    for color, t in done_+[(base, t) for t in tris]:
        for i in t:
            if i not in corner:
                corner[i] = fk.sk.bm.verts.new(at[i][0])
        if len({*t}) == 3:
            f = fk.sk.bm.faces.new([corner[i] for i in t])
            f.material_index, f.smooth = list(fk.sk.materials).index(color), True


def stoneform(x, y, z, w, d, h, seed_=0, cuts=3, mossy=.62, base=None):
    """A boulder: a ball squared off, roughened, faceted; moss on what looks up."""
    import bmesh
    from mathutils import noise
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=cuts, radius=1)
    o = Vector((seed_*7.3, seed_*3.1, seed_*1.7))
    for v in bm.verts:
        p = v.co.copy()
        m = max(abs(p.x), abs(p.y), abs(p.z))
        p = p.lerp(p/m, .55)
        n = noise.noise(p*1.1+o)*.3+noise.noise(p*2.6+o)*.13
        p *= 1+n
        p.z = max(p.z, -.75)
        v.co = Vector((x+p.x*w/2, y+p.y*d/2, z+p.z*h/2))
    crusted(bm, base or rock, [(green, lambda q, n: n.z-mossy+.02+.4*noise.noise(q*.6+o)+.2*noise.noise(q*2.3+o))])
    bm.free()


@piece('A mossy boulder', 1500)
def rock_a():
    stoneform(0, 0, .5, 3.4, 2.8, 3.8, 1)   # deep enough to stand on a slope
    solid(0, 0, .3, 2.8, 2.3, 3.4, 12)
    for a in (20, 150, 260):
        x, y, _ = polar(0, 0, 1.75, a)
        plant(x, y, -.05, .45, 'fern', 2)


@piece('Three mossy boulders with ferns', 2500)
def rock_b():
    for x, y, w, d, h, s in ((0, 0, 4.6, 3.6, 3.8, 2), (2.9, 1.2, 2.4, 2.2, 1.9, 3), (-2.5, 1.5, 2.0, 2.4, 1.5, 4)):
        stoneform(x, y, h*.15, w, d, h*1.35, s, 2 if s > 2 else 3)
        solid(x, y, h*.05, w*.82, d*.82, h*1.3)
    for x, y in ((1.6, 2.2), (-1, 2.3), (-3.4, .2), (3.6, -.6)):
        plant(x, y, -.05, .5, ('fern', 'bough')[x > 0], 2)


@piece('Falls: a ledge of rock over which water drops 14 m', 7500)
def falls():
    # The lip is at 0, behind it (-Y) the land; the river runs in front, 14 m down.
    rows = ((-2.2, -1.6, 13, 5, 4.4, 5), (0, -1.0, 6, 5, 3.0, 6), (-5.4, .4, 4.6, 4.4, 9, 7), (5.6, .4, 4.8, 4.6, 8, 8), (-3.4, 1.0, 3.2, 3.6, 5, 9))
    for i, (x, y, z, w, d, h, s) in enumerate(((0, -2.6, -4.2, 13, 5.5, 9, 5), (-5.6, -.6, -8.6, 6, 5.4, 12, 6), (5.8, -.8, -9.2, 6, 5, 12, 7),
                                               (0, -1.6, -11.2, 9, 5, 9, 8), (-3.2, 1.8, -13.4, 3.6, 3.2, 4, 9), (3.6, 2.1, -13.6, 3.2, 3, 3.6, 10))):
        stoneform(x, y, z, w, d, h, s, 3 if i < 4 else 2, mossy=.72, base=bank_rock)
        solid(x, y, z-.2, w*.8, d*.8, h*.92)
    w = 3.1
    line = [(-3.6, .34), (-.6, .3), (.3, .1), (.75, -.9), (1.15, -4), (1.5, -8), (1.9, -13.4)]
    cols = 9
    def sheet(dy, c, a, b, wob):
        rows_ = []
        for k, (y, z) in enumerate(line):
            rows_.append([(a+(b-a)*i/cols, y+dy+wob*math.sin(i*2.1+k*.7)*min(1, max(0, -z/3)), z) for i in range(cols+1)])
        for back in (False, True):
            loft(rows_, c, closed=False, flip=back)
    sheet(0, water, -w, w, .16)
    for a, b in ((-2.9, -1.5), (-.9, .5), (1.2, 2.8)):
        sheet(.14, foam, a, b, .12)
    spray_ = round_(0, 2.8, 3.8, 18)
    cap(spray_, -13.32, foam)
    for x, y, z in ((-3.8, -.4, .1), (3.9, -.6, .1), (-5.8, 1.4, -2.7), (6, 1.2, -3.2)):
        tuft(x, y, z, .8)
        plant(x*1.1, y+.5, z-.2, .6, 'fern', 3)


@piece('A ledge of mossy rock for a river bank, 10 m long, 12 m high', 4000)
def crag():
    for x, y, z, w, d, h, s in ((-2.4, -1.6, -5.2, 8, 6, 12.6, 11), (3.2, -1.2, -7, 6.4, 5.4, 11, 12), (.6, 1.4, -10.4, 5.4, 4, 6.4, 13)):
        stoneform(x, y, z, w, d, h, s, 3 if s < 13 else 2, mossy=.66, base=bank_rock)
        solid(x, y, z-.2, w*.8, d*.8, h*.92)
    for x, y, z in ((-3, -.6, .5), (3, -.8, -2.0), (.8, 1.6, -7.6)):
        tuft(x, y, z, .9)


# ---- where a yard ends -------------------------------------------------------------------------------
def verge_(w, d):
    """Between a road and a yard: X along the road, its edge at 0, the yard towards +Y. Flat enough to drive over."""
    cap(rect(0, d/2, w, d-.3), .012, moss)
    for i in range(int(w/1.5)):                          # the coping along the road, flush, a joint every metre and a half
        x = -w/2+.75+1.5*i
        z = .045+rng.uniform(-.006, .006)
        face([(x-.72, .02, z), (x+.72, .02, z), (x+.72, .42, z), (x-.72, .42, z)], shell if i % 4 else jade, (0, 0, 1))
        face([(x-.72, .02, -.3), (x+.72, .02, -.3), (x+.72, .02, z), (x-.72, .02, z)], shell, (0, -1, 0))
    rows = max(1, int((d-.5)/1.1))
    y = .5
    for r_ in range(rows):                               # slabs that thin out from both sides, moss between
        x, deep = -w/2, (d-.5)/rows
        while x < w/2-.3:
            l = min(rng.choice((1.1, 1.5, 2.1, 2.6)), w/2-x)
            mid = min(r_, rows-1-r_)
            if l > .5 and rng.random() < (.82, .6, .46)[min(mid, 2)]:
                z, q = .035+rng.uniform(-.008, .008), .05
                face([(x+q, y+q, z), (x+l-q, y+q, z), (x+l-q, y+deep-q, z), (x+q, y+deep-q, z)], rng.choice((pave, pave, stone, slate)), (0, 0, 1))
            elif rng.random() < .75:
                plant(x+l/2, y+deep/2+rng.uniform(-.2, .2), .01, .26, rng.choice(('fern', 'fern', 'lupin')), 2, rng.uniform(.22, .4))
            x += l
        y += deep
    solid(0, d/2, -.13, w, d, .3)


@piece('Verge between a road and a yard, 24 by 6 m: a flush coping, slabs that thin out, moss and low fern', 2600)
def verge_long(): verge_(24, 6)


@piece('Verge between a road and a yard, 12 by 6 m', 1400)
def verge(): verge_(12, 6)


@piece('Verge between a road and a yard, 6 by 6 m', 800)
def verge_half(): verge_(6, 6)


@piece('Verge between a road and a yard, 6 by 2.5 m', 500)
def verge_slim(): verge_(6, 2.5)


@piece('Stepping slabs in moss, 5 m across', 500)
def verge_patch():
    cap(round_(0, 0, 2.5, 12), .012, moss)
    for i in range(9):
        a, q = i*2.39996, 2.0*math.sqrt((i+.4)/9)
        x, y, s_ = q*math.cos(a), q*math.sin(a), rng.uniform(.34, .5)
        z = .035+rng.uniform(-.008, .008)
        face([(x-s_, y-s_*.8, z), (x+s_, y-s_*.8, z), (x+s_, y+s_*.8, z), (x-s_, y+s_*.8, z)], rng.choice((pave, stone, slate)), (0, 0, 1))
        plant(x*1.05+.6, y*1.05+.4, .01, .25, 'fern', 2, rng.uniform(.2, .35))
    solid(0, 0, -.13, 4.4, 4.4, .3)
