# Part of frontier_assembly.py: homes, the landmark, the square, the water and the bridge.

RUN = 4/math.tan(math.radians(SLOPE))
night = fk.paint('Dark rooms', '3d5a5c', .12, .2)


def shut(poly, z, h=4., gaps=(), sill=1.1, head=3.1, wide=3.4, lit=.45, every=None):
    """A storey nobody enters: some of its rooms are lit."""
    n = max(1, round(length(poly)/(every or wide+.9)))
    lights, darks = [], []
    for i in range(n):
        s = length(poly)*(i+.5)/n
        x, y = at(poly, s)
        if any(math.dist((x, y), (g.x, g.y)) < g.w/2+wide/2+.2 for g in gaps):
            continue
        (lights if rng.random() < lit else darks).append(Opening(x, y, wide, z+sill, z+head, 'glass'))
    k = len(fk._solids)
    wall(poly, z, z+h, .3, shell, shell, list(gaps)+lights, glow, frame, hard=False)
    # The dark rooms are laid over it: a second pass would draw the wall twice.
    for o in darks:
        s = nearest(poly, o.x, o.y)
        skirt(poly, [(.03, o.z0), (.03, o.z1)], night, (s-o.w/2, s+o.w/2))
        with fine():
            for j in (-.5, 0, .5):
                x, y = at(poly, s+j*o.w)
                box(x, y, (o.z0+o.z1)/2, .12, .16, o.z1-o.z0, frame, math.degrees(math.atan2(*heading(poly, s+j*o.w))))
    # What one sees in a lit room from outside: the dark of its furniture, and a curtain.
    for i, o in enumerate(lights):
        s, side = nearest(poly, o.x, o.y), (-1, 1)[i % 2]
        a, b = sorted((s-side*o.w*.46, s+side*o.w*(.02, .2)[i % 3 == 0]))
        skirt(poly, [(.03, o.z0), (.03, o.z0+(.62, .8, .5)[i % 3])], night, (a, b))
        a, b = sorted((s+side*o.w*.48, s+side*o.w*.27))
        skirt(poly, [(.035, o.z0), (.035, o.z1)], canvas, (a, b))
    del fk._solids[k:]
    return lights+darks


def hull(poly, z0, z1, ease=.45):
    """The solids of a house that is shut: its whole outline."""
    lay(grow(poly, .1), z0, z1, ease=ease)


def balcony(poly, s, wide, z, out=1.6):
    """A white tray on a wall, planted at its edge."""
    a, b = s-wide/2, s+wide/2
    skirt(poly, [(0, z-.3), (out-.3, z-.3), (out, z), (out, z+.9), (out-.18, z+.9), (out-.18, z+.05), (0, z+.05)], [shade, shell, shell, shell, shell, pave], (a, b))
    n = heading(poly, s)
    for q, k in ((a, -1), (b, 1)):
        p, v = Vector(at(poly, q)), Vector(heading(poly, q))
        o = p+v*out
        face([(*p, z-.3), (*o, z-.3), (*o, z+.9), (*p, z+.9)], shell, (-v.y*k, v.x*k, 0))
        face([(*p, z), (*o, z), (*o, z+.9), (*p, z+.9)], shell, (v.y*k, -v.x*k, 0))
    for i in range(max(2, round(wide/1.1))):
        x, y = at(poly, a+(i+.5)*wide/max(2, round(wide/1.1)))
        plant(x+n[0]*(out-.5), y+n[1]*(out-.5), z+.4, .5, 'bough', 2, .9)


# ---- homes ---------------------------------------------------------------------------------------

@piece('Canopy home: an S of two floors one can walk through, with a roof garden')
def home_a():
    path = bezier((-11.5, -3.2), (-3, -3.4), (3, 3.4), (11.5, 3.2), 9)
    body = along(path, 8.6)
    base(body)
    doors = [Opening(-3.2, 2.4, 1.6, FLOOR, 2.7), Opening(4, -2.6, 1.6, FLOOR, 2.7), Opening(15, 3, 1.6, FLOOR, 2.7)]
    floor(body, FLOOR, 1.3, wood)
    storey(body, FLOOR, 4-FLOOR, doors, 1.02, 3)
    storey(body, 4, 3.8, [Opening(-9, 2, 2.6, 5.1, 6.6, 'open')], 1.0, 2.9)
    hole, head = flight(9.8, 4.9, FLOOR, 4, 255, c=wood)
    floor(grow(body, -.05), 4, .35, wood, ceil, holes=[hole], turn=255)
    well(hole, 4, 255)
    hole2, _ = flight(-9.8, -4.9, 4, 7.8, 75, c=wood)
    floor(grow(body, -.05), 7.8, .35, moss, ceil, holes=[hole2], turn=75)
    well(hole2, 7.8, 75)
    lip(body, 4, .3)
    lip(body, 7.8, 1.1)
    parapet(body, 7.8)
    lamps(body, 3.63, 2.4, 4)
    lamps(body, 7.43, 2.4, 4)
    for x, y in ((0, 5), (0, -5)):
        rib(body, nearest(body, x, y), 1.7, .5, 9.1)
    # Rooms.
    for a, b, z in ((-3.2, -1.2, FLOOR), (2.0, 1.2, 4)):
        wall([(a, b-3.0), (a, b-.4)], z, z+3.6, .2, plaster, plaster, (), closed=False)
    s = Set(-9.4, -2.6, FLOOR, 0)
    with fine():
        s.box(0, 0, .74, 2, 1, .08, wood)
        s.box(0, 0, .36, .3, .3, .7, frame)
        for a, b in ((-1.5, 0), (1.5, 0), (0, 1), (0, -1)):
            s.box(a, b, .24, .5, .5, .46, jade, .05)
    s.solid(0, 0, 0, .8, 2, 1)
    counter(-7.4, -6.4, FLOOR, 3.2, 0, .7, 2)
    for x, y, z, t in ((9.4, .9, FLOOR, 75), (12.6, 3.0, 4, 90), (-12.6, -2.6, 4, 90)):
        s = Set(x, y, z, t)
        with fine():
            s.box(0, 0, .25, 2.1, 1.1, .4, wood, .04)
            s.box(0, 0, .52, 2.0, 1.0, .2, canvas, .08)
            s.box(-.75, 0, .7, .4, .8, .16, shell, .06)
        s.solid(0, 0, 0, .6, 2.1, 1.1)
    rack(13.2, 1.2, FLOOR, 2.2, 150, 2, .5, crop=False)
    rack(-4.4, -2.6, 4, 2.2, 90, 2, .6)
    rooftop(body, 7.8, 1.2, r=.7)
    x, y = 9, 3.2
    spin(x, y, [(1.3, 7.8), (1.3, 8.2), (1.1, 8.3), (1.0, 8.0)], shell, 12)
    cap(round_(x, y, 1.05, 12), 7.9, glow)
    spin(x, y, [(1.1, 8.3), (.8, 8.7), (.05, 9)], glass, 12)
    solid(x, y, 8.3, 2.2, 2.2, 1)
    vent(-12, -2.4, 7.8, 30)
    entry(body, doors[0], FLOOR)
    entry(body, doors[1], FLOOR)
    spot('roof', 2, .6, 7.8, 0)
    spot('post.0', 5, 2, 7.8, 0)


@piece('Terraced crescent of homes, stepped back floor by floor round a garden')
def home_b():
    low = crescent(0, 9, 9, 18.5, 196, 344)
    mid = crescent(0, 9, 11, 18.5, 208, 332)
    top = crescent(0, 9, 13, 18.5, 226, 314)
    base(low)
    gaps = [Opening(*polar(0, 9, 9, a)[:2], 1.6, .1, 2.6) for a in (225, 270, 315)]
    shut(low, 0, 4, gaps)
    for g, a in zip(gaps, (225, 270, 315)):
        x, y, t = polar(0, 9, 9.2, a)
        box(x, y, 1.35, 1.5, .1, 2.5, wood, t)
        x, y, t = polar(0, 9, 8.4, a)
        box(x, y, 2.85, 2.6, 1.4, .2, jade, t, bevel=.05)
        x, y, t = polar(0, 9, 8.5, a)
        with fine():
            box(x, y, 2.73, 1.4, .2, .05, warm, t)
    cap(grow(low, -.02), 4, pave)
    lip(low, 4, .95)
    shut(mid, 4, 3.6)
    cap(grow(mid, -.02), 7.6, moss)
    lip(mid, 7.6, .95)
    shut(top, 7.6, 3.6)
    cap(grow(top, -.02), 11.2, moss)
    lip(top, 11.2, .8)
    hull(low, -1, 4.6)
    hull(mid, 4.6, 8.2)
    hull(top, 8.2, 11.9)
    for a, z in ((236, 8.8), (304, 12.3), (252, 12.3)):
        x, y, t = polar(0, 9, 18.5, a)
        rib(low, nearest(low, x, y), 1.8, .4, z-3.6 if z < 9 else 5)
        rib(top if z > 9 else mid, nearest(top if z > 9 else mid, x, y), 1.8, 4 if z < 9 else 7.4, z)
    for poly, z, r in ((low, 4, .75), (mid, 7.6, .65), (top, 11.2, .7)):
        rooftop(poly, z+.1, .75, r=r)
    x, y, t = polar(0, 9, 16, 270)
    spin(x, y, [(1.5, 11.2), (1.5, 11.8), (.9, 12.2), (.05, 12.4)], glass, 12)
    cap(round_(x, y, 1.45, 12), 11.35, glow)
    vent(*polar(0, 9, 16, 245)[:2], 11.2, 25)
    mast(*polar(0, 9, 17, 296)[:2], 11.2, 4, 2)


@piece('Pod house: a rounded home that overhangs its porch')
def home_c():
    low = round_rect(0, -.6, 9, 8.4, 2.6, 1.4)
    up = round_rect(0, 0, 12, 11, 4, 1.6)
    base(low)
    door = Opening(-1.6, 3.6, 1.6, .1, 2.6)
    shut(low, 0, 3.6, [door], wide=2.4)
    box(-1.6, 3.5, 1.35, 1.6, .1, 2.6, wood)
    cap(up, 3.3, shade, False)
    skirt(up, [(-.6, 3.3), (0, 3.7), (0, 4)], shell)
    got = shut(up, 4, 3.4, sill=.9, head=2.8, wide=3)
    skirt(up, [(.0, 3.2), (.35, 3.3), (.45, 3.9), (.3, 4.4), (0, 4.5)], shell)
    cap(grow(up, -.02), 7.4, moss)
    lip(up, 7.4, .7)
    for s in (.12, .62):
        rib(up, length(up)*s, 1.5, 3.4, 8.1, .66)
    balcony(up, nearest(up, 1, 6), 5, 4.2)
    for x, y in ((-4.6, 4.2), (4.6, 4.2)):
        sk.tube([(x, y, -1), (x*.98, y, 3.4)], .22, shell, 8, smooth=True)
        solid(x, y, 1.6, .4, .4, 3.4)
    for i in range(3):
        block(-1.6, 4.1+.35*i, -.8, .3-.1*i, 2.4, .5, stone)
    hull(low, -1, 3.4)
    hull(up, 3.4, 8)
    rooftop(up, 7.5, 1, r=.65)
    spin(1.4, -.6, [(1.4, 7.4), (1.4, 8), (.8, 8.4), (.05, 8.6)], glass, 12)
    cap(round_(1.4, -.6, 1.35, 12), 7.55, glow)
    bar((-3, -2, 7.4), (-3, -2, 9.4), .16, metal, 6)


@piece('Low gallery house for a corner, with a planted roof')
def home_d():
    body = along(bezier((-8, 0), (-3, 3.5), (3, 3.5), (8, 0), 7), 7.4)
    base(body)
    door = [Opening(0, 6.4, 1.6, .1, 2.6), Opening(-5.4, -2, 1.6, .1, 2.6)]
    shut(body, 0, 4, door)
    for x, y, t in ((0, 6.2, 0), (-5.2, -1.85, 206)):
        box(x, y, 1.35, 1.6, .1, 2.6, wood, t)
    cap(grow(body, -.02), 4, moss)
    lip(body, 4, .9)
    up = round_rect(1, 2.3, 7.4, 6, 2.6, 1.4)
    shut(up, 4, 3.2, wide=2.6, lit=.7)
    cap(grow(up, -.02), 7.2, moss)
    lip(up, 7.2, .6)
    rib(up, length(up)*.4, 1.4, 4, 7.9)
    hull(body, -1, 4.7)
    hull(up, 4.7, 7.7)
    rooftop(body, 4.05, .9, r=.7)
    rooftop(up, 7.25, 1, r=.5)


@piece('Homes stepped up round a jade stair tower, seven floors')
def home_e():
    low = along(bezier((-15, -3.5), (-5, 4.5), (5, 4.5), (15, -3.5), 9), 10)
    mid = along(bezier((-9.5, .8), (-3, 3.6), (4, 3.4), (11, -1), 7), 8.6)
    top = along(bezier((-4, 2.2), (0, 3), (4, 2.4), (8, .6), 5), 7.4)
    core = round_rect(-1.5, -1.2, 7.6, 8.4, 1.8, 1.2)
    base(low)
    gaps = [Opening(k*9, 6, 1.6, .1, 2.6) for k in sides]+[Opening(0, -4, 1.6, .1, 2.6)]
    z = 0
    for poly, floors in ((low, 2), (mid, 2), (top, 1)):
        for i in range(floors):
            shut(poly, z, 3.7, gaps if z == 0 else (), .9, 2.9)
            z += 3.7
            lip(poly, z, .28 if i < floors-1 else .95, .55)
        cap(grow(poly, -.02), z, moss if poly is not low else pave)
        hull(poly, z-3.7*floors-(1 if poly is low else -.9), z+.9)
        rooftop(poly, z+.05, 1.0, r=.85)
    for g in gaps:
        s = nearest(low, g.x, g.y)
        (x, y), n = at(low, s), heading(low, s)
        t = math.degrees(math.atan2(*n))
        box(x, y, 1.35, 1.5, .1, 2.5, wood, t)
        box(x+n[0]*.6, y+n[1]*.6, 2.85, 2.6, 1.3, .2, jade, t, bevel=.05)
        with fine():
            box(x+n[0]*.6, y+n[1]*.6, 2.72, 1.5, .2, .05, warm, t)
    # The stair tower: jade, a glazed slot up its back and front, a white crown.
    h = 23.5
    wall(core, 0, h, .3, jade, jade, hard=False)
    lay(core, -1, h+1)
    for t in (180, 0):
        d = way(t)
        y = -1.2+d[1]*4.23
        for i in range(5 if t else 1):
            q = (2.2 if t else z+1.6)+i*3.7
            city.pane(-1.5+d[0], y, q+.4, 2.4, 2.8, t, glow if (i+t) % 3 else night)
            with fine():
                box(-1.5, y, q+.4, .1, .12, 2.8, frame, t)
    lip(core, h, .9, .5)
    cap(grow(core, -.02), h, moss)
    for x, y in ((-3.4, 0), (.2, -3)):
        tuft(x, y, h, .9)
    mast(-1.5, -1.5, h, 5, 3)
    for k, poly, z0, z1 in ((-13, low, .4, 8.3), (13.5, low, .4, 8.3), (8.5, mid, 7.5, 15.7)):
        rib(poly, nearest(poly, k, 8 if poly is low else 5), 1.7, z0, z1, .66)
    for x, z_ in ((-6, 4.0), (6, 4.0), (3.5, 11.4)):
        poly = low if z_ < 8 else mid
        balcony(poly, nearest(poly, x, 9), 4.4, z_)


# ---- the landmark --------------------------------------------------------------------------------

SKY = 20.


def spin(x, y, profile, c, n=24, flip=False):
    """Turned like a lathe, but open at both ends."""
    loft([[(x+q*math.cos(math.tau*i/n), y+q*math.sin(math.tau*i/n), h) for i in range(n)] for q, h in profile], c, flip=flip)


def saucer(rad, z, under, dome, doors=(), balcony_=2.4, holes=(), turn=0., n=40):
    """A round deck on a stem: ribs beneath, a ribbon of glass, a white rim, a glass dome."""
    body, rim = round_(0, 0, rad, n, math.pi/n), round_(0, 0, rad+balcony_, n, math.pi/n)
    under = [(q, h) for q, h in under]
    loft([[(q*math.cos(math.tau*(i+.5)/n), q*math.sin(math.tau*(i+.5)/n), h) for i in range(n)] for q, h in under], shell)
    for i in range(n//2):
        a = math.tau*i/(n//2)
        d = Vector((math.cos(a), math.sin(a), 0))
        s = Vector((-d.y, d.x, 0))*.16
        line = [d*q+Vector((0, 0, h)) for q, h in under]
        for p, q in zip(line, line[1:]):
            v = (q-p).normalized()
            o = Vector((v.z*d.x, v.z*d.y, -v.dot(d)))*.34
            for k in sides:
                face([p+s*k, q+s*k, q+s*k+o, p+s*k+o], jade if i % 5 == 0 else frame, s*k)
            face([p-s+o, p+s+o, q+s+o, q-s+o], jade if i % 5 == 0 else frame, o)
    floor(rim, z, .45, pave, None, holes=holes, turn=turn)
    cap(rim, z-.45, shade, False, [turned(*h, turn) for h in holes])
    skirt(rim, [(-.5, z-1.1), (.5, z-1.1), (1.0, z-.5), (1.0, z+.6), (.6, z+1.1), (0, z+1.1), (0, z)], shell)
    wall(grow(rim, .12), z, z+1.1, .35, shell, shell)
    wall(body, z, z+4, .35, shell, plaster, list(doors)+ribbon(body, z+.95, z+3.2, doors), glass, frame)
    # The roof, white panels with jade spokes, and the dome in its middle.
    ring = round_(0, 0, dome, n, math.pi/n)
    over = [(0, z+3.7), (1.9, z+3.8), (2.4, z+4.2), (2.2, z+4.7), (.6, z+5.0)]
    skirt(body, over, [shade, shell, shell, shell])
    outer = grow(body, .6)
    loft([[(x, y, z+5.0) for x, y in outer], [(x, y, z+5.5) for x, y in ring]], shell)
    loft([[(x, y, z+3.7) for x, y in body], [(x, y, z+3.9) for x, y in ring], [(x, y, z+5.5) for x, y in ring]], ceil, flip=True)
    for i in range(10):
        a = math.tau*i/10
        d, s = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))*.45
        p, q = d*(rad+.5)+Vector((0, 0, z+5.05)), d*(dome+.05)+Vector((0, 0, z+5.55))
        face([p-s, p+s, q+s*.7, q-s*.7], jade, (0, 0, 1))
    m, h = 16, dome*.5
    prof = [(dome*math.cos(math.radians(t)), z+5.5+h*math.sin(math.radians(t))) for t in (0, 22, 45, 68, 86)]
    spin(0, 0, [(dome+.25, z+5.35), (dome+.25, z+5.75), (dome-.05, z+5.75), (dome-.05, z+5.4)], frame, n)
    spin(0, 0, prof, glass, 24)
    for i in range(12):
        a = math.tau*i/12
        with fine():
            for (q0, h0), (q1, h1) in zip(prof, prof[1:]):
                bar((q0*math.cos(a), q0*math.sin(a), h0), (q1*math.cos(a), q1*math.sin(a), h1), .09, shell, 4)
    lathe(0, 0, [(1.5, z+5.4+h), (1.5, z+5.9+h), (.7, z+6.4+h), (0, z+6.5+h)], shell, 12)
    lay(outer, z+4, z+4.6)
    lay(round_(0, 0, dome, 16), z+4.6, z+5.5+h*.8, ease=1.2)
    return body


@piece('Great observatory: a saucer on a stem, a hall with a truck bay at its foot', 30000)
def observatory():
    z = SKY
    # The hall at the foot, two floors high, with a terrace on it.
    foot = round_(0, 0, 15, 30, 0)
    base(foot)
    floor(foot, FLOOR, 1.4, slate)
    ways = [Opening(0, 15, 6.2, FLOOR, 4.95), Opening(13, -7.5, 1.8, FLOOR, 2.7), Opening(-13, -7.5, 1.8, FLOOR, 2.7), Opening(0, -15, 1.8, FLOOR, 2.7)]
    wall(foot, FLOOR, 8, .4, shell, plaster, ways+ribbon(foot, 1.1, 3.1, ways)+[o for o in ribbon(foot, 5.6, 7.2, [ways[0]])], glass, frame)
    stem = round_(0, 0, 6, 24, 0)
    down = [Opening(6*math.cos(math.radians(a)), 6*math.sin(math.radians(a)), 1.6, h, h+2.5) for a, h in ((-75, FLOOR), (210, FLOOR), (40, 4), (250, 8))]
    slits = [Opening(6*math.cos(math.radians(a)), 6*math.sin(math.radians(a)), .9, h, h+2.2, 'glass') for a, h in ((22, 9.4), (158, 9.4), (112, 12.4), (22, 14), (202, 14))]
    wall(stem, FLOOR, z-.45, .4, shell, plaster, down+slits, glass, frame)
    deck_ = clip(foot, 0, -1, -30)
    floor(foot, 8, .4, pave, None, holes=[(0, 0, 8, 8)])
    cap(foot, 7.6, ceil, False, [rect(0, 0, 8, 8)])
    lip(foot, 8, 1.1)
    for a in (32, 148, 212, 328):
        rib(foot, nearest(foot, *polar(0, 0, 15, a)[:2]), 1.7, .5, 9.3)
    parapet(foot, 8)
    ring = crescent(0, 0, 6, 9.8, 132, 408, False, False)
    floor(ring, 4, .3, deck, ceil, metal)
    line = arc(0, 0, 9.7, 134, 406, 2.6)
    rail(line, 4, ochre)
    for a in (132, 408):
        t = math.radians(a)
        rail([(6*math.cos(t), 6*math.sin(t)), (9.7*math.cos(t), 9.7*math.sin(t))], 4, ochre)
    # Eight fins carry the saucer.
    for i in range(8):
        a = math.tau*i/8
        d = Vector((math.cos(a), math.sin(a), 0))
        s = Vector((-d.y, d.x, 0))*.45
        prof = [(5.8, 8), (8.2, 8), (7.6, 12), (8.2, 15), (10.6, 17.4), (14, 18.9), (5.8, 18.9)]
        pts = [d*q+Vector((0, 0, h)) for q, h in prof]
        for k in sides:
            face([p+s*k for p in pts], shell, s*k)
        for p, q in zip(pts[1:5], pts[2:6]):
            v = (q-p).normalized()
            face([p-s, p+s, q+s, q-s], jade, Vector((v.z*d.x, v.z*d.y, -v.dot(d))))
        m = d*7
        solid(m.x, m.y, 12.5, .9, 2.4, 9, math.degrees(math.atan2(d.x, d.y)))
    # Stairs in the stem: five flights, back and forth.
    for i in range(5):
        k = 1 if i % 2 == 0 else -1
        h = 4*i or FLOOR
        stairs(-.95*k, -RUN/2*k, h, 4*(i+1), 0 if k > 0 else 180, stone, 1.6, ochre, 'r' if k > 0 else 'r')
        if i < 4:
            half = clip(round_(0, 0, 5.7, 24), 0, k, RUN/2)
            floor(half, 4*(i+1), .25, pave, ceil, stone)
        with fine():
            box(0, 5.3*k, 4*i+3.4, 1.8, .1, .12, strip)
    hole = (-.95, .18*RUN, 1.9, .64*RUN)
    ends = [Opening(q*21, 0, 2.2, z, z+2.7) for q in sides]+[Opening(0, q*21, 1.8, z, z+2.6) for q in sides]
    under = [(6.2, z-6), (7.2, z-3.4), (12, z-2), (21.4, z-1.2), (23.2, z-1.1)]
    body = saucer(21, z, under, 10.5, ends, 2.4, [hole])
    with fine():
        rail([(-1.95, -.8), (-1.95, RUN/2)], z, ochre)
        rail([(.1, -.8), (.1, RUN/2)], z, ochre, hard=True)
    rail([(-1.95, -.85), (.1, -.85)], z, ochre)
    # Gaps in the balcony's parapet where the glass bridges come in.
    keep = []
    for s in fk._solids:
        c = s['center']
        if s['kind'] == 'box' and abs(c[1]-(z+.55)) < .1 and abs(s['half'][1]-.55) < .01 and abs(c[2]) < 2.2 and abs(c[0]) > 22:
            continue
        keep.append(s)
    fk._solids[:] = keep
    for q in sides:
        for y in sides:
            solid(q*23.3, y*2.6, z+.55, .4, 2.4, 1.1, q*y*-6)
    # The survey hall: a telescope under the dome, consoles in two rings, cover all round.
    lathe(5.8, 0, [(1.9, z), (1.9, z+.5), (1.2, z+.6), (1., z+1.9)], shell, 14, hard=True)
    sk.tube([(8.4, 0, z+1.6), (3.2, 0, z+6.6)], .95, shell, 14, smooth=True)
    sk.tube([(8.5, 0, z+1.5), (8.1, 0, z+1.9)], 1.05, jade, 14, smooth=True)
    sk.tube([(3.6, 0, z+6.2), (3.1, 0, z+6.7)], 1.08, jade, 14, smooth=True)
    solid(7, 0, z+2.6, 3, 1.9, 2)
    for i in range(9):
        a = 40*i+20
        x, y, t = polar(0, 0, 13, a)
        console(x, y, z, t, 2.6)
    for i in range(8):
        a = 45*i+22.5
        x, y, t = polar(0, 0, 18.2, a)
        (rack if i % 2 else counter)(x, y, z, 3.2, t+(90 if i % 2 else 0))
    for i in range(12):
        x, y, t = polar(0, 0, 16, 30*i+15)
        with fine():
            box(x, y, z+3.72, 2.4, .24, .08, strip, t)
    x, y = 0, 0
    for i in range(4):
        a = 90*i+45
        x, y, t = polar(0, 0, 16.6, a)
        spot('work.%d' % i, x, y, z, t)
    for i in range(14):
        x, y, t = polar(0, 0, 22.2, 360*i/14+13)
        if abs(y) > 3:
            plant(x, y, z+.02, .5, 'bough', 2, .8)
    # The hall's things.
    for x, y, t in ((-9, 8.4, 40), (10.4, 5.4, 110), (-11.8, 0, 90)):
        rack(x, y, FLOOR, 3.2, t, 2.2, crop=False)
    counter(8.6, -8.6, FLOOR, 3.4, 135)
    counter(-7.6, -9.6, FLOOR, 3.4, 220)
    cases(5.4, 10.8, FLOOR, 12, high=1.9)
    cases(-5.6, 11, FLOOR, -20)
    fk.point('bay', 0, 10.8, FLOOR, 0)
    for i, (x, y) in enumerate(((-4.6, 8.6), (4.8, 8.4), (7.6, 9.2))):
        spot('stock.%d' % i, x, y, FLOOR, 0)
    for i in range(10):
        x, y, t = polar(0, 0, 13.6, 36*i+8)
        tuft(x, y, 8, .7)
    spot('door', 14.6, -8.4, 0, 120)
    spot('door', -14.6, -8.4, 0, 240)
    spot('roof', 0, -11, 8, 180)
    spot('post.0', 0, 22.2, z, 0)
    spot('post.1', 0, -22.2, z, 180)
    spot('capture', -10, 0, z, 90)
    plaque(0, 15.02, 6.3, .3)
    mast(1.2, 0, z+11.9, 6)


@piece('Small observatory: a saucer on a slim stem, reached by a glass bridge', 14000)
def observatory_s():
    z = SKY
    under = [(2.8, z-7), (3.4, z-3.6), (6.5, z-2), (12.2, z-1.1), (13.4, z-1.1)]
    lathe(0, 0, [(5, -1.6), (4.6, .5), (3.4, 1.4), (2.8, 6), (2.8, z-6.9)], shell, 20)
    fk.disc_solid(0, 0, 4.4, -1.4, 1.1, 12)
    fk.disc_solid(0, 0, 2.8, 1.1, z-.5, 10)
    for i in range(6):
        a = math.tau*i/6
        d = Vector((math.cos(a), math.sin(a), 0))
        s = Vector((-d.y, d.x, 0))*.3
        pts = [d*q+Vector((0, 0, h)) for q, h in ((2.6, 0), (4.6, .4), (3.5, 5), (3.5, 13), (4.4, 16.2), (8, 18.2), (2.6, 18.2))]
        for k in sides:
            face([p+s*k for p in pts], shell, s*k)
        for p, q in zip(pts[1:5], pts[2:6]):
            v = (q-p).normalized()
            face([p-s, p+s, q+s, q-s], jade, Vector((v.z*d.x, v.z*d.y, -v.dot(d))))
    doors = [Opening(q*12, 0, 2.2, z, z+2.7) for q in sides]+[Opening(0, 12, 1.8, z, z+2.6)]
    saucer(12, z, under, 5.6, doors, 1.4, n=28)
    keep = [s for s in fk._solids if not (abs(s['center'][1]-(z+.55)) < .1 and abs(s['half'][1]-.55) < .01 and abs(s['center'][2]) < 2 and abs(s['center'][0]) > 12.5)]
    fk._solids[:] = keep
    lathe(0, 0, [(1.3, z), (1.3, z+.6), (.8, z+1), (.7, z+2.4)], shell, 12, hard=True)
    sk.tube([(.9, 0, z+2.2), (-1.4, 0, z+5.4)], .6, shell, 12, smooth=True)
    for i in range(5):
        x, y, t = polar(0, 0, 8.2, 72*i+54)
        (console if i % 2 else counter)(x, y, z, turn=t, w=2.6)
    for i in range(8):
        x, y, t = polar(0, 0, 9.8, 45*i+22)
        with fine():
            box(x, y, z+3.72, 1.8, .22, .08, strip, t)
    mast(0, 0, z+9, 5)


@piece('Glass bridge between two saucers, 14 m, its floor 20 m up', 3000)
def skybridge():
    z, l = SKY, 14
    floor(rect(0, 0, l, 3.4), z, .5, deck, metal, shell)
    for k in sides:
        solid(0, k*1.75, z+1.4, l, .2, 2.8)
    n = 12
    for a, b, c in ((-l/2, l/2, glass),):
        ring = lambda x: [(x, 1.75*math.cos(math.pi*i/8), z+1.2+1.75*math.sin(math.pi*i/8)) for i in range(9)]
        lo = lambda x: [(x, 1.75, z)]+ring(x)+[(x, -1.75, z)]
        loft([lo(a), lo(b)], c, closed=False)
        loft([lo(a), lo(b)], c, closed=False, flip=True)
    solid(0, 0, z+3.05, l, 3.4, .2)
    for i in range(6):
        x = -l/2+.4+(l-.8)*i/5
        pts = [(x, 1.85, z-.7)]+[(x, 1.85*math.cos(math.pi*j/8), z+1.2+1.85*math.sin(math.pi*j/8)) for j in range(9)]+[(x, -1.85, z-.7)]
        sk.tube(pts, .14, shell if i % 2 else jade, 5)
    for k in sides:
        bar((-l/2, k*1.5, z-.8), (l/2, k*1.5, z-.8), .2, shell, 8)
        with fine():
            bar((-l/2, k*1.62, z+1.05), (l/2, k*1.62, z+1.05), .05, ochre, 5)
            box(0, k*1.62, z+.1, l, .05, .08, warm)


# ---- the square ----------------------------------------------------------------------------------

@piece('Council tower: a jade stem in white shells over a hall that is open on four sides')
def tower():
    foot = round_(0, 0, 10.5, 24, math.pi/24)
    base(foot)
    floor(foot, FLOOR, 1.4, pave)
    four = [Opening(*polar(0, 0, 10.5, a)[:2], 2.4, FLOOR, 2.9) for a in (0, 90, 180, 270)]
    storey(foot, FLOOR, 5-FLOOR, four, 1.05, 3.6)
    floor(grow(foot, -.05), 5, .4, pave, ceil)
    lip(foot, 5, 1.1)
    parapet(foot, 5)
    lamps(foot, 4.55, 3, 5)
    core = round_rect(0, 0, 8, 8, 2.2, 1.3)
    wall(rect(0, 0, 5.4, 5.4), FLOOR, 4.6, .3, jade, jade)
    for i in range(4):
        x, y, t = polar(0, 0, 6.6, 90*i+45)
        counter(x, y, FLOOR, 2.8, t)
        x, y, t = polar(0, 0, 9.4, 90*i+45)
        tuft(x, y, 5, .8)
    top = 34
    wall(core, 5, top, .3, jade, jade, hard=False)
    lay(core, 5, top)
    for j in range(7):
        z = 8+3.6*j
        with fine():
            for turn in (0, 90, 180, 270):
                d = way(turn)
                city.pane(d[0]*4.05, d[1]*4.05, z, 2.8, 2.1, turn, glow if (j*3+turn//90) % 3 else night)
                box(d[0]*4.05, d[1]*4.05, z, .1, .1, 2.1, frame, turn)
    # White shells wrap round it at different heights, as leaves round a stalk.
    for a, z0, z1, wide in ((35, 9, 27, 120), (155, 13, 31, 110), (275, 7, 23, 120)):
        out = 1.5
        pts = arc(0, 0, 5.6, a-wide/2, a+wide/2, 1.1)
        inn = arc(0, 0, 4.9, a-wide/2, a+wide/2, 1.1*4.9/5.6)
        n = len(pts)
        def hh(i):
            q = abs(2*i/(n-1)-1)
            return z0+3*q*q, z1-6*q*q
        a0 = [(*p, hh(i)[0]) for i, p in enumerate(pts)]
        a1 = [(*p, hh(i)[1]) for i, p in enumerate(pts)]
        b0 = [(*p, hh(i)[0]) for i, p in enumerate(inn)]
        b1 = [(*p, hh(i)[1]) for i, p in enumerate(inn)]
        for row, flip in (((a0, a1), False), ((b0, b1), True), ((a1, b1), False), ((a0, b0), True)):
            loft(row, shell, closed=False, flip=flip, level=True)
        for i in (0, -1):
            face([a0[i], a1[i], b1[i], b0[i]], shell, (Vector(a0[i])-Vector(a0[1 if i == 0 else -2])))
    solid(0, 0, 18, 10.6, 10.6, 18, 45)
    # A garden deck, the council's room under the crown, and the mark on all four sides.
    crown = round_(0, 0, 7.6, 24, 0)
    spin(0, 0, [(4.2, top-4.6), (6.8, top-1.4), (7.6, top-1.2)], shell, 24)
    storey(crown, top-1.2, 4.6, (), .9, 3.4)
    lip(crown, top+3.4, .9)
    cap(grow(crown, -.02), top+3.4, moss)
    hull(crown, top-1.4, top+4.3)
    for i in range(6):
        x, y, t = polar(0, 0, 6.4, 60*i)
        tuft(x, y, top+3.4, .8)
    for turn in (0, 90, 180, 270):
        d = way(turn)
        plaque(d[0]*10.5, d[1]*10.5, 4.2, .24, turn)
    mast(0, 0, top+3.4, 9, 4)
    hoop_z = top+9
    spin(0, 0, [(3.4, hoop_z), (3.8, hoop_z+.2), (3.4, hoop_z+.4), (3.1, hoop_z+.2), (3.4, hoop_z)], shell, 24)
    for i in range(4):
        x, y, _ = polar(0, 0, 3.4, 90*i)
        bar((0, 0, hoop_z+1.4), (x, y, hoop_z+.2), .05, metal, 4)
    spot('door', 0, 12, 0, 0)


@piece('Gallery that curves round the square: shops under an arcade, a walk with planting on the roof')
def arcade():
    # Its middle stands 100 m from the middle of the square, which is towards +Y.
    a0, a1 = 270-12.6, 270+12.6
    cy = 99.5
    whole = crescent(0, cy, 94, 104.6, a0, a1, True, True, 3.4)
    rooms = crescent(0, cy, 98.2, 104.2, a0+.6, a1-.6, False, False, 3.4)
    skirt(whole, [(0, -1.5), (0, FLOOR)], stone)
    cap(whole, FLOOR, pave)
    lay(whole, -1.4, FLOOR)
    n = 5
    fronts, backs = [], []
    for i in range(n):
        a = a0+(a1-a0)*(i+.5)/n
        x, y, _ = polar(0, cy, 98.2, a)
        fronts.append(Opening(x, y, 4.6 if i % 2 else 2.0, FLOOR, 3.0))
        if i % 2 == 0:
            for k in sides:
                fronts.append(Opening(*polar(0, cy, 98.2, a+k*1.45)[:2], 2.2, 1.0, 3.0, 'glass'))
        x, y, _ = polar(0, cy, 104.2, a)
        backs.append(Opening(x, y, 1.8, FLOOR, 2.7) if i in (1, 3) else Opening(x, y, 4, 1.4, 2.9, 'glass'))
    wall(rooms, FLOOR, 4.2, .35, shell, plaster, fronts+backs, glass, frame)
    for i in range(1, n):
        a = a0+(a1-a0)*i/n
        p, q = polar(0, cy, 98.5, a), polar(0, cy, 101.2 if i % 2 else 103.9, a)
        wall([p[:2], q[:2]], FLOOR, 4.2, .2, plaster, plaster, closed=False)
    floor(grow(whole, -.05), 4.6, .4, pave, ceil)
    lip(whole, 4.6, 1.0)
    # The stair comes up at one end, from behind.
    a = a0-1.4
    top = Opening(*polar(0, cy, 104.6, a0+.9)[:2], 2.0, 4.6, 5.7)
    parapet(whole, 4.6, gaps=[top])
    x, y, t = polar(0, cy, 105.55, a0+1.4)
    d = way(t+90)                       # along the back wall
    run = (4.6)/math.tan(math.radians(SLOPE))
    fx, fy = x-d[0]*(run+.0), y-d[1]*(run+.0)
    stairs(fx, fy, 0, 4.6, t+90, stone, 1.6, ochre, 'r')
    lx, ly = x+d[0]*1.1, y+d[1]*1.1
    block(lx, ly, -1.2, 4.6, 2.2, 1.7, stone, t)
    o = way(t)
    p, q = (lx+o[0]*.8+d[0]*1.05, ly+o[1]*.8+d[1]*1.05), (lx+o[0]*.8-d[0]*1.1, ly+o[1]*.8-d[1]*1.1)
    rail([q, p, (lx-o[0]*.75+d[0]*1.05, ly-o[1]*.75+d[1]*1.05)], 4.6, ochre)
    for i in range(n+1):
        a = a0+(a1-a0)*i/n
        x, y, t = polar(0, cy, 94.7, a)
        s = Set(x, y, 0, t)
        s.box(0, 0, 2.3, .8, .7, 4.4, jade if i in (0, n) else shell, .08)
        s.solid(0, 0, 0, 4.2, .8, .7)
        with fine():
            s.box(0, -.42, 3.3, .3, .12, .5, warm)
    with fine():
        for i in range(12):
            a = a0+(a1-a0)*(i+.5)/12
            x, y, t = polar(0, cy, 96.6, a)
            box(x, y, 4.15, 1.4, .2, .06, strip, t)
            x, y, t = polar(0, cy, 101, a)
            box(x, y, 4.15, 1.6, .2, .06, strip, t)
    for i in range(n):
        a = a0+(a1-a0)*(i+.5)/n
        x, y, t = polar(0, cy, 101.4, a)
        if i % 2:
            counter(x, y, FLOOR, 4, t, 1, 4)
            spot('work.%d' % (i//2), *polar(0, cy, 102.6, a)[:2], FLOOR, t+180)
        else:
            (rack if i != 2 else counter)(x, y, FLOOR, 3.4, t+90, crop=i == 0) if i != 2 else counter(x, y, FLOOR, 3, t)
        x, y, t = polar(0, cy, 96.4, a+1.4)
        if i % 2 == 0:
            s = Set(x, y, FLOOR, t)
            with fine():
                s.box(0, 0, .42, 2.2, .5, .1, wood)
                for k in sides:
                    s.box(k*.8, 0, .2, .2, .4, .36, frame)
            s.solid(0, 0, 0, .47, 2.2, .5)
        # On the roof beds that break the long view.
        x, y, t = polar(0, cy, 99.4, a)
        s = Set(x, y, 4.6, t)
        s.box(0, 0, .35, 4.6, 1.6, .7, shell, .06)
        s.box(0, 0, .72, 4.3, 1.3, .06, soil)
        s.solid(0, 0, 0, .75, 4.6, 1.6)
        for k in range(4):
            p = s.at(-1.6+1.07*k, 0)
            plant(p.x, p.y, 5.3, .75, ('bough', 'fern', 'lupin', 'bough')[(i+k) % 4], 2, 1.3)
    for a, k in ((a0-2.2, 0), (a1+2.2, 1)):
        x, y, t = polar(0, cy, 99, a)
        plaque(x, y, 3.0, .0001) if False else None
    spot('post.0', *polar(0, cy, 95.5, 266)[:2], 4.6, 0)
    spot('door', *polar(0, cy, 93, 270)[:2], 0, 0)


@piece('Ring gate over a trail, with the Assembly ring and dot', 3000)
def gate():
    r = 5.2
    arch(0, 0, r, 2.6, 1.1, 1.8, shell, 1, 20, 3.6)
    arch(0, 0, r-.62, 2.6, .14, 1.0, warm, 1, 20, 2.2)
    for y in sides:
        arch(0, y*.75, r+.58, 2.6, .16, .3, jade, 1, 20, 2.4)
    for k in sides:
        block(k*r, 0, -1, .7, 2, 2.6, stone)
        solid(k*r, 0, 2.6, 1.1, 1.8, 4.6)
        solid(k*4.5, 0, 5.8, 1.6, 1.8, 1.8)
        solid(k*2.6, 0, 7.3, 3, 1.8, 1.4)
        for y in sides:
            tuft(k*6.7, y*1.1, -.05, .8)
            plant(k*6.4, y*2.0, 0, .5, 'lupin', 2)
    solid(0, 0, 7.9, 3.4, 1.8, 1.2)
    for y in sides:
        plaque(0, y*.92, 7.8, .24, 0 if y > 0 else 180)


# ---- the water -----------------------------------------------------------------------------------

CHANNEL = 8.6


def trough(y0, y1, posts=6.):
    """The aqueduct between two places along Y: a beam, a glass channel with water, a walk beside it."""
    z, m, l = CHANNEL, (y0+y1)/2, y1-y0
    box(0, m, z-.75, 3.4, l, 1.1, stone)
    box(0, m, z-.1, 5.2, l, .2, shell)
    box(3.6, m, z-.22, 2.4, l, .3, deck)
    solid(.6, m, z-.6, 6.6, l, 1.4) if False else None
    solid(0, m, z-.7, 3.4, l, 1.2)
    solid(3.5, m, z-.2, 2.6, l, .3)
    for x, c in ((-1.95, shell), (1.95, shell)):
        box(x, m, z+.35, .3, l, .7, c)
        box(x, m, z+2.75, .26, l, .3, c)
        face([(x, y0, z+.7), (x, y1, z+.7), (x, y1, z+2.6), (x, y0, z+2.6)], glass, (x, 0, 0))
    face([(-1.8, y0, z+2.1), (1.8, y0, z+2.1), (1.8, y1, z+2.1), (-1.8, y1, z+2.1)], stream, (0, 0, 1))
    face([(-1.8, y0, z+.12), (1.8, y0, z+.12), (1.8, y1, z+.12), (-1.8, y1, z+.12)], pave, (0, 0, 1))
    solid(0, m, z+1.4, 4.2, l, 3.0)
    n = max(1, round(l/posts))
    for i in range(n+1):
        y = y0+.2+(l-.4)*i/n
        for x in sides:
            box(x*2.02, y, z+1.5, .34, .4, 2.9, frame)
        box(0, y, z+2.85, 4.3, .4, .2, frame)
    rail([(4.7, y0), (4.7, y1)], z-.07, ochre)
    with fine():
        bar((2.3, y0, z+.45), (2.3, y1, z+.45), .16, jade, 6)
        for i in range(n):
            y = y0+(l)*(i+.5)/n
            box(2.12, y, z+1.9, .06, .5, .16, warm)


def pier(y, foot=-2.5):
    """A leg under the channel, that spreads at its foot and its head."""
    z = CHANNEL
    fk.tier(0, y, foot, 1.2, 5-.3*foot-.75, 2.4-.08*foot, 3, 1.6, stone)
    fk.tier(0, y, 1.2, z-3.2, 3, 1.6, 2.4, 1.4, stone)
    fk.tier(0, y, z-3.2, z-1.2, 2.4, 1.4, 5.4, 1.8, stone, hard=False)
    solid(0, y, z-2.2, 4, 1.6, 2)
    box(2.9, y, z-.9, 3.4, .5, .5, stone, roll=-14)


def loop(foot):
    r, z, wide, deep = 13.2, CHANNEL+2.4, 2.3, 3.6
    n = 40
    def ring(q, y, a=0, b=360, m=n):
        return [(q*math.cos(math.radians(a+(b-a)*i/m)), y, z+q*math.sin(math.radians(a+(b-a)*i/m))) for i in range(m if b-a == 360 else m+1)]
    o, i_, h = r+wide/2, r-wide/2, deep/2
    # Shell on the outside and on both cheeks, a dark groove with a rack in the middle of the inside.
    loft([ring(o-.35, h), ring(o, h-.35), ring(o, -h+.35), ring(o-.35, -h)], shell, over=False)
    for y, f in ((h, True), (-h, False)):
        loft([ring(i_+.25, y), ring(o-.35, y)], shell, flip=not f)
    for y0, y1 in ((-h, -h*.45), (h*.45, h)):
        loft([ring(i_+(.25 if y0 == -h else 0), y0), ring(i_+(.25 if y1 == h else 0), y1)], shell, flip=False)
    loft([ring(i_+.5, -h*.45), ring(i_+.5, h*.45)], frame, flip=False)
    for y, f in ((-h*.45, 1), (h*.45, -1)):
        loft([ring(i_, y), ring(i_+.5, y)], frame, flip=f < 0)
    # Plates that lap over the rim, jade at the shoulders.
    for k in range(20):
        a = 18*k
        jadeish = k in (2, 7)
        if 215 < a < 325:
            continue
        w = 15 if jadeish else 1.6
        for_, b = a+(1.5 if jadeish else 8), 0
        c = jade if jadeish else frame
        loft([ring(o-.3, h+.06, for_, for_+w, 4 if jadeish else 1), ring(o+.06, h-.3, for_, for_+w, 4 if jadeish else 1),
              ring(o+.06, -h+.3, for_, for_+w, 4 if jadeish else 1), ring(o-.3, -h-.06, for_, for_+w, 4 if jadeish else 1)], c, closed=False)
        for y, f in ((h+.05, False), (-h-.05, True)):
            loft([ring(i_+.4, y, for_, for_+w, 4 if jadeish else 1), ring(o-.3, y, for_, for_+w, 4 if jadeish else 1)], c, closed=False, flip=f is False)
    # The solids: a box for each of sixteen sides that stands over the ground.
    for k in range(16):
        a = math.radians(22.5*k)
        x, h_ = r*math.cos(a), z+r*math.sin(a)
        if h_ > -1.5:
            solid(x, 0, h_, 2*o*math.tan(math.pi/16), deep, wide, 0, 0, -(90-22.5*k)+180)
    with fine():
        # Ochre maintenance rails and platforms on the ring.
        for y in sides:
            pts = [(q[0], y*(h-.35), q[2]) for q in ring(o+.55, 0, 25, 155, 14)]
            sk.tube(pts, .05, ochre, 4)
            for k in range(0, 15, 2):
                q = ring(o, 0, 25, 155, 14)[k]
                bar((q[0], y*(h-.35), q[2]), pts[k], .04, ochre, 4)
    for s in sides:
        a = math.radians(90-s*62)
        x, h_ = i_*math.cos(a), z+i_*math.sin(a)
        box(x-s*.9, 0, h_-.4, 2.2, deep+1.4, .2, deck)
        with fine():
            for y in sides:
                fk.rail([(x-s*2, y*(h+.6), h_-.3), (x+s*.2, y*(h+.6), h_-.3)], 0, ochre, hard=False)
            fk.rail([(x-s*2, -h-.6, h_-.3), (x-s*2, h+.6, h_-.3)], 0, ochre, hard=False)
        block(s*(math.sqrt(r*r-z*z)+.2), 0, foot, .7, 5.4, 5.6, stone)
    for s in sides:                              # struts hold the channel in the ring
        bar((s*2.4, 0, CHANNEL-.4), (s*(i_-1.2), 0, z-5.4), .3, frame, 6)
        bar((s*2.4, 0, CHANNEL+2.9), (s*(i_-1.4), 0, z+5.6), .22, frame, 6)
    trough(-12, 12)
    for y in sides:
        pier(y*8, foot-.5)
    mast(0, .4, z+o, 3.5, 2)


@piece('Loop aqueduct: 24 m of glass channel with a walk, carried through a great white ring')
def aqueduct(): loop(-2)


@piece('Loop aqueduct on tall legs, for the river')
def aqueduct_river(): loop(-19)


@piece('Head of the aqueduct: a stair up to its walk and a fall into a round pool', 9000)
def aqueduct_head():
    # The channel comes from behind (-Y) and falls into the pool in front.
    z = CHANNEL
    trough(-8, -1.8, 6)
    pier(-5)
    fk.tier(0, -.6, -1.5, z+3.4, 6.4, 2.8, 5.6, 2.4, shell)
    box(0, .75, z+2.2, 4.6, .4, .9, jade)
    skirtx = 1.9
    face([(-skirtx, .66, z+1.9), (skirtx, .66, z+1.9), (skirtx, 1.5, z+1.3), (-skirtx, 1.5, z+1.3)], stream, (0, 0, 1))
    face([(-skirtx, 1.5, z+1.3), (skirtx, 1.5, z+1.3), (skirtx*1.1, 2.2, .7), (-skirtx*1.1, 2.2, .7)], foam, (0, 1, 0))
    rim = round_(0, 6.4, 6.4, 28)
    wall(rim, -1, 1, .5, shell, stone, hard=False)
    wall(rim, .1, 1, .5, shell, stone)
    lip_ = round_(0, 6.4, 6.4, 28)
    skirt(lip_, [(0, .8), (.2, .85), (.2, 1.05), (-.6, 1.05), (-.6, .8)], shell)
    cap(round_(0, 6.4, 5.95, 28), .72, water)
    cap(round_(0, 6.4, 5.95, 28), -.2, pave)
    for a in (20, 70, 120, 165, 330):
        x, y, _ = polar(0, 6.4, 5.1, a)
        plant(x, y, .3, .55, 'reed', 2, 1.6)
    # The stair: two flights beside the head.
    x = 6.6
    s0 = (x, -1.4+RUN+0)
    run = CHANNEL/2/math.tan(math.radians(SLOPE))
    stairs(6.4, 2.6, 0, z/2, 180, stone, 1.6, ochre, 'l')
    y = 2.6-run
    floor(rect(7.3, y-.9, 3.5, 1.8), z/2, .3, deck, stone, stone)
    rail([(5.6, y-.1), (5.6, y-1.75), (9, y-1.75), (9, y-.1)], z/2, ochre)
    solid(7.3, y-.9, z/4-.3, 3.2, 1.5, z/2)
    box(7.3, y-.9, z/4-.3, 3.0, 1.3, z/2, stone)
    stairs(8.2, y, z/2, z-.05, 0, stone, 1.6, ochre, 'r')
    e = y+run
    floor(rect(6.75, e+.9, 4.5, 1.8), z-.05, .3, deck, stone, stone)
    rail([(9, e), (9, e+1.8), (4.6, e+1.8), (4.6, e+.3)], z-.05, ochre)
    floor(rect(3.9, (-1.8+e)/2-.0, 1.8, e+1.8+1.8-.0), z-.06, .24, deck, stone, stone) if e > -1.8 else None
    fix = e
    rail([(4.75, -1.8), (4.75, e)], z-.06, ochre)
    solid(8.6, e+1.2, z/2-.5, .5, .5, z-1)
    box(8.6, e+1.2, z/2-.5, .5, .5, z-1, frame)
    spot('post', 7.3, y-.9, z/2, 180)
