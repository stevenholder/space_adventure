# Part of frontier_assembly.py: the buildings that do a job.

def rooftop(poly, z, inset=1.5, green=True, r=.6):
    """Planting along the edge of a roof."""
    with fine():
        line = grow(poly, -inset)
        n = round(length(line)/1.9)
        for i in range(n):
            if rng.random() < .72:
                x, y = at(line, length(line)*(i+rng.random()*.6)/n)
                tuft(x, y, z, r*rng.uniform(.6, 1.15))


def open_part(poly, nx, ny, d):
    """The outline without the side that was cut along x*nx+y*ny = d: from, to in metres."""
    s = 0
    for a, b in zip(poly, poly[1:]+poly[:1]):
        l = math.dist(a, b)
        if l > 1 and all(abs(p[0]*nx+p[1]*ny-d) < .01 for p in (a, b)):
            return s+l, s+length(poly)
        s += l


@piece('Field station: curved survey labs round a truck yard, with a jade core')
def station():
    cx, cy, r0, r1 = 0, 8, 12.5, 23.5
    # The core: the truck bay, a gallery at its back, a plant room above that joins the two roofs.
    core = round_rect(0, -10, 12, 15, 1.4)
    y0, y1 = -17.5, -2.5
    base(core)
    floor(core, FLOOR, 1.3, slate)
    doors = [Opening(0, y1, 6, FLOOR, 4.9), Opening(0, y0, 1.8, FLOOR, 2.7)]
    for k in sides:
        doors += [Opening(k*6, -8, 1.8, FLOOR, 2.7), Opening(k*6, -13.6, 1.8, 4, 6.6), Opening(k*6, -8, 1.8, 8, 10.6)]
    wall(core, FLOOR, 12, .4, jade, plaster, doors+[Opening(0, y1, 6.4, 5.6, 7.3, 'glass'), Opening(0, y1, 7, 9, 11, 'open'),
         Opening(0, y0, 6, 5.1, 7.1, 'glass'), Opening(0, y0, 6, 9.1, 11, 'open')], glass, frame)
    floor(rect(0, -14.2, 11.3, 6.), 4, .3, deck, ceil, metal)
    rail([(-5.6, -11.2), (5.6, -11.2)], 4, ochre)
    floor(grow(core, -.05), 8, .4, slate, ceil)
    floor(grow(core, -.05), 12, .35, pave, ceil)
    lip(core, 12, 1.0)
    for k in sides:
        with fine():
            box(k*2.6, -7, 7.55, .2, 6, .08, strip)
            box(k*2.6, -14, 3.66, .2, 3.6, .06, strip)
            box(k*2.6, -10, 11.6, .2, 9, .08, strip)
    fk.point('bay', 0, -6.8, FLOOR, 0)
    for i, (x, y) in enumerate(((-4.4, -5), (4.4, -5), (-4.4, -11.6), (4.4, -11.6))):
        spot('stock.%d' % i, x, y, FLOOR, 0)
    cases(-4.5, -15.6, FLOOR, 8, high=1.9)
    cases(3.4, -14.8, FLOOR, -12)
    counter(-2.6, -16.4, 4, 3.4)
    vent(-2.6, -12.6, 8, 0, 2.4, 1.6, 1.9)
    vent(2.8, -11, 8, 90, 2.6, 1.6, 1.9)
    pump(-1.2, -7, 8, 0, .8)
    # The wings.
    for k in sides:
        a, b = (270, 344) if k > 0 else (196, 270)
        ring = clip(crescent(cx, cy, r0, r1, a, b, k < 0, k > 0), k, 0, 5.95)
        mid = 312 if k > 0 else 228
        yard, field, end = polar(cx, cy, r0, mid+k*4), polar(cx, cy, r1, mid-k*2), polar(cx, cy, 18, (b if k > 0 else a)+k*15)
        ground = [Opening(yard[0], yard[1], 1.8, FLOOR, 2.7), Opening(field[0], field[1], 1.8, FLOOR, 2.7),
                  Opening(k*5.95, -8, 2.2, FLOOR, 2.8)]
        above = [Opening(k*5.95, -13.6, 2.2, 4, 6.7), Opening(*polar(cx, cy, r1, mid+k*22)[:2], 5, 5.1, 6.7, 'open')]
        base(ring, part=open_part(ring, k, 0, 5.95))
        floor(ring, FLOOR, 1.3, slate)
        storey(ring, FLOOR, 4-FLOOR, ground, 1.02, 3.0)
        storey(ring, 4, 4, above)
        # One wing has the stairs to the upper floor, the other those to the roof.
        x, y, _ = polar(cx, cy, 20.2, mid+k*(4 if k > 0 else 1))
        turn = -(mid+4) if k > 0 else 180-(mid-1)
        d = way(turn)
        run = 4/math.tan(math.radians(SLOPE))
        z = FLOOR if k > 0 else 4
        hole, head = flight(x-d[0]*run/2, y-d[1]*run/2, z, 4 if k > 0 else 8, turn)
        floor(grow(ring, -.05), 4, .35, slate, ceil, holes=[hole] if k > 0 else (), turn=turn if k > 0 else 0)
        floor(grow(ring, -.05), 8, .35, moss, ceil, holes=[hole] if k < 0 else (), turn=turn if k < 0 else 0)
        well(hole, 4 if k > 0 else 8, turn)
        hall = open_part(ring, k, 0, 5.95)
        lip(ring, 4, .3, part=hall)
        lip(ring, 8, 1.1, part=hall)
        parapet(ring, 8, 1.1, gaps=[Opening(k*5.95, -8, 2.2, 8, 9)])
        lamps(ring, 3.63, 2.6, 5)
        lamps(ring, 7.63, 2.6, 5)
        for s in (.16, .3) if k > 0 else (.72, .86):
            rib(ring, length(ring)*s, 1.6, .5, 9.3)
        # Work places: benches along the windows, racks across the room.
        for j, (r, t, w) in enumerate(((14.4, 12, 3.2), (14.4, -14, 3.2), (21.4, 24, 3.4), (21.4, -20, 2.6))):
            px, py, look = polar(cx, cy, r, mid+k*t)
            counter(px, py, FLOOR, w, look)
            qx, qy, _ = polar(cx, cy, r+(1.1 if r < 18 else -1.1), mid+k*t)
            spot('work.%d' % (j+(4 if k > 0 else 0)), qx, qy, FLOOR, look+(180 if r < 18 else 0))
        for t in (19, 27):
            px, py, look = polar(cx, cy, 18, mid+k*t)
            rack(px, py, FLOOR, 3, look+90)
        for t, r in ((-16, 16), (14, 15), (26, 19)):
            px, py, look = polar(cx, cy, r, mid+k*t)
            (rack if t != 14 else counter)(px, py, 4, 3, look+(90 if t != 14 else 0))
        rooftop(ring, 8, 1.4)
        x, y, look = polar(cx, cy, 18, mid+k*18)
        spin(x, y, [(2.3, 8), (2.3, 8.5), (2.1, 8.6), (2.0, 8.3)], shell, 16)
        cap(round_(x, y, 2.05, 16), 8.12, glow)
        spin(x, y, [(2.1, 8.55), (1.6, 9.3), (.7, 9.75), (.05, 9.85)], glass, 16)
        solid(x, y, 8.7, 3.8, 3.8, 1.4, look)
        vent(*polar(cx, cy, 16, mid-k*14)[:2], 8, look)
        spot('post.%d' % (0 if k > 0 else 1), *polar(cx, cy, 21.5, mid+k*8)[:2], 8, polar(cx, cy, 1, mid)[2])
        spot('door', *polar(cx, cy, r0-1.2, mid+k*4)[:2], 0, polar(0, 0, 1, mid)[2]+180)
    for k in sides:                              # a screen by each yard door: no place sees them all
        block(k*5.2, -.5, -.6, 2.2, .35, 2.8, shell, bevel=.08)
        box(k*5.2, -.5, 2.26, .5, 3, .12, jade)
    spot('roof', 0, -6, 8, 0)
    spot('capture', 0, 6, 0, 0)
    dish(3, -13, 12, 2.2, 150)
    mast(-3.6, -14.6, 12, 7)
    vent(-2.5, -8, 12)
    plaque(0, y1-.0, 8.25, .22)


def barrel(x, y0, y1, r, z, c, squash=1., n=12, bands=(), thick=0., a=0, b=180, hard=True, inner=None):
    """A vault along Y with its solids, one box for each two of its sides."""
    vault(x, y0, y1, r, z, c, squash, n, 0, a, b, thick, inner)
    if hard:
        for i in range(0, n, 2):
            t0, t1 = (math.radians(a+(b-a)*(i+k)/n) for k in (0, 2))
            p, q = [Vector((x+r*math.cos(t), z+r*squash*math.sin(t))) for t in (t0, t1)]
            m = (p+q)/2
            solid(m.x, (y0+y1)/2, m.y, (q-p).length+.05, y1-y0, .22, 0, 0, -math.degrees(math.atan2(q.y-p.y, q.x-p.x)))


def arch(x, y, r, z, wide, deep, c, squash=1., n=14, down=0., a=0, b=180):
    """A rib of square section over (x, z) that stands across Y; down: how far its feet go on."""
    def ring(yy, q):
        pts = [(x+q*math.cos(math.radians(a+(b-a)*i/n)), yy, z+q*squash*math.sin(math.radians(a+(b-a)*i/n))) for i in range(n+1)]
        return ([(x+q, yy, z-down)] if down else [])+pts+([(x-q, yy, z-down)] if down else [])
    p, q = y-deep/2, y+deep/2
    o, i = r+wide/2, r-wide/2
    loft([ring(p, o), ring(q, o)], c, closed=False, flip=True, over=True)
    loft([ring(p, i), ring(q, i)], c, closed=False, over=True)
    loft([ring(p, i), ring(p, o)], c, closed=False, smooth=False, flip=True)
    loft([ring(q, i), ring(q, o)], c, closed=False, smooth=False)


def fan(x, y, r, z, c, squash=1., n=12, out=1, low=None):
    """The glazed or walled end of a vault, down to `low`."""
    pts = [(x+r*math.cos(math.radians(180*i/n)), y, z+r*squash*math.sin(math.radians(180*i/n))) for i in range(n+1)]
    if low is not None:
        pts = [(x+r, y, low)]+pts+[(x-r, y, low)]
    face(pts, c, (0, out, 0))


@piece('Glass tunnel: a barrel-vaulted growing house with a packing hall and a truck bay')
def tunnel():
    # 18 wide, 56 deep. In front the packing hall under a white shell, behind it the glass nave.
    r, z, front, hall, back = 8.4, 1.5, 28, 13, -28
    plan = rect(0, 0, 18, 56)
    floor(plan, FLOOR, 1.5, slate, None, stone)
    # The nave: a low wall with open flaps, glass over it, ribs of shell.
    side = [Opening(k*9, y, 1.8, FLOOR, 2.7) for k, y in ((1, -4), (-1, -14))]
    vents = [Opening(k*9, y, 3.4, 1.15, 2.15, 'open') for k in sides for y in (8, -20, -9 if k > 0 else -3)]
    wall([(9, back), (9, hall)], FLOOR, 2.9, .4, shell, plaster, [o for o in side+vents if o.x > 0], glass, frame, closed=False)
    wall([(-9, hall), (-9, back)], FLOOR, 2.9, .4, shell, plaster, [o for o in side+vents if o.x < 0], glass, frame, closed=False)
    barrel(0, back+.3, hall, 8.8, 2.7, glass, .82, 14)
    n = 7
    for i in range(n+1):
        y = back+.5+(hall-back-.5)*i/n
        big = i % 2 == 0
        arch(0, y, 8.95, 2.7, .55 if big else .24, .8 if big else .24, shell if big else frame, .82, 14, 2.6 if big else 0)
        if big and 0 < i < n:
            for k in sides:
                solid(k*8.95, y, 1.4, .5, .8, 2.8)
    with fine():
        for a in (22, 48, 90, 132, 158):
            t = math.radians(a)
            bar((8.75*math.cos(t), back+.4, 2.7+8.75*.82*math.sin(t)), (8.75*math.cos(t), hall, 2.7+8.75*.82*math.sin(t)), .06, frame, 4)
    wall([(-9, back), (9, back)], FLOOR, 2.7, .4, shell, plaster, [Opening(-3, back, 1.8, FLOOR, 2.7)], glass, frame, closed=False)
    fan(0, back+.2, 8.7, 2.7, glass, .82, 14, -1)
    for s in (-1, 1):
        solid(s*2.9, back+.2, 5.4, 5.8, .2, 5.4)
    # The hall.
    wall([(9, hall-.2), (9, front)], FLOOR, 5.4, .4, shell, plaster, [Opening(9, 22, 1.8, FLOOR, 2.7), Opening(9, 17.5, 3, 1.1, 2.6, 'open')], glass, frame, closed=False)
    wall([(-9, front), (-9, hall-.2)], FLOOR, 5.4, .4, shell, plaster, [Opening(-9, 17.5, 3, 1.1, 2.6, 'glass')], glass, frame, closed=False)
    wall([(9, front), (-9, front)], FLOOR, 5.4, .4, jade, plaster, [Opening(-2.2, front, 6, FLOOR, 4.9), Opening(5.6, front, 1.8, FLOOR, 2.7)], glass, frame, closed=False)
    wall([(-8.8, hall), (8.8, hall)], FLOOR, 6.8, .3, plaster, plaster, [Opening(0, hall, 3.2, FLOOR, 3), Opening(6.7, hall, 1.8, 4, 6.4), Opening(-6.2, hall, 3, 1.1, 2.6, 'glass')], glass, frame, closed=False)
    barrel(0, hall-.3, front+1.2, 9.5, 5.2, shell, .62, 14, thick=.4, inner=ceil)
    arch(0, front+.9, 9.4, 5.2, .9, 1.1, jade, .62, 14, 0)
    fan(0, front-.1, 9.1, 5.2, glass, .62, 14, 1)
    with fine():
        for x in (-5, -1.7, 1.7, 5):
            h = 9.1*.62*math.sqrt(1-(x/9.1)**2)
            box(x, front-.1, 5.2+h/2, .12, .2, h, frame)
        for k in sides:
            box(k*3, (hall+front)/2, 10, .3, 11, .1, strip)
            bar((k*3, (hall+front)/2-4, 10), (k*3, (hall+front)/2-4, 10.5), .03, frame, 4)
        moon(0, front+.02, 8.2, .8, 0)
    # A gallery over the back of the hall leads onto the catwalk along the nave.
    floor(rect(5.1, 15.6, 7.0, 5.0), 4, .3, deck, ceil, metal, holes=())
    rail([(6.8, 18.1), (1.6, 18.1), (1.6, 13.3)], 4, ochre)
    foot = 18.1+4/math.tan(math.radians(SLOPE))
    h = stairs(7.7, foot, FLOOR, 4, 180, metal, 1.6, ochre, 'r')
    # The catwalk.
    floor(rect(6.7, -7.3, 1.9, 40.3), 4, .16, deck, metal, metal)
    rail([(5.75, 12.7), (5.75, -25.2)], 4, ochre)
    rail([(7.65, 12.7), (7.65, -23.5)], 4, ochre)
    with fine():
        for y in range(-26, 13, 6):
            box(6.7, y, 1.95, .14, .14, 3.75, frame)
    for y in range(-26, 13, 6):
        solid(6.7, y, 2, .2, .2, 3.9)
    run = 4/math.tan(math.radians(SLOPE))
    floor(rect(4.8, -26.4, 2, 2), 4, .16, deck, metal, metal)
    rail([(3.8, -27.4), (5.8, -27.4)], 4, ochre)
    stairs(4.8, -25.4+run, FLOOR, 4, 180, metal, 1.6, ochre, 'lr')
    # Beds and racks, in rows that hide one from the next.
    for i, y in enumerate((8.8, 3.2, -2.4, -8, -13.6, -19.2)):
        for j, x in enumerate((-6.3, -2.6, 2.6)):
            if (i+j) % 3 == 0:
                rack(x, y, FLOOR, 4.4, 90, 2.2, 1.0)
                continue
            box(x, y, .52, 1.7, 4.6, .9, stone)
            box(x, y, .93, 1.5, 4.4, .12, soil)
            solid(x, y, .55, 1.7, 4.6, 1.0)
            kind = ('fern', 'salad', 'bough', 'lupin')[(i+2*j) % 4]
            for q in range(5):
                plant(x+rng.uniform(-.2, .2), y-1.8+.9*q, .95, .58, kind, 2, {'salad': .6, 'bough': 1.5}.get(kind, 1.1))
    for i, y in enumerate((6, -5.2, -16.4)):
        spot('work.%d' % i, -4.4, y, FLOOR, (90, 270, 90)[i])
        bar((-4.4, y+2, 7.6), (-4.4, y-2, 7.6), .08, cool, 5)
    counter(-6.8, 14.6, FLOOR, 3.6, 0)
    cases(-7.6, 22, FLOOR, 5, high=1.9)
    cases(-7.6, 20.4, FLOOR, -8)
    cases(4.2, 23.8, FLOOR, 12, high=1.2)
    counter(5.6, 14.2, 4, 3, 0)
    fk.point('bay', -2.2, 22.6, FLOOR, 0)
    for i, (x, y) in enumerate(((-6.6, 25.4), (2.4, 16.5), (2.4, 20.5))):
        spot('stock.%d' % i, x, y, FLOOR, 0)
    spot('post.0', 5, 16.5, 4, 0)
    spot('post.1', 6.7, -10, 4, 270)
    spot('door', 5.6, 29.4, 0, 0)
    spot('door', -3, -29.4, 0, 180)
    plaque(5.6, front+.02, 4.1, .3)


@piece('Pump hall: four great pumps under a white barrel vault, with galleries on both sides')
def pumphall():
    # 32 wide, 44 deep. The vault runs front to back.
    w, d, r = 32, 44, 16
    y0, y1 = -d/2, d/2
    floor(rect(0, 0, w, d), FLOOR, 1.6, slate, None, stone)
    for k in sides:
        x = k*16
        line = [(x, y0), (x, y1)] if k > 0 else [(x, y1), (x, y0)]
        gaps = [Opening(x, 6 if k > 0 else -8, 1.8, FLOOR, 2.7), Opening(x, -13 if k > 0 else 13, 4, 1.1, 2.4, 'open'), Opening(x, -2.5, 4, 5.1, 6.6, 'open'),
                Opening(x, 13 if k > 0 else 4, 4, 1.1, 2.6, 'glass')]
        wall(line, FLOOR, 7, .45, shell, plaster, gaps, glass, frame, closed=False)
    front = [Opening(0, y1, 6.4, FLOOR, 5), Opening(-11.5, y1, 1.8, FLOOR, 2.7), Opening(8.4, y1, 5, 1.1, 2.7, 'glass'), Opening(-6.4, y1, 3, 1.1, 2.7, 'open')]
    wall([(16, y1), (-16, y1)], FLOOR, 7, .45, shell, plaster, front, glass, frame, closed=False)
    wall([(-16, y0), (16, y0)], FLOOR, 7, .45, shell, plaster, [Opening(11, y0, 1.8, FLOOR, 2.7), Opening(0, y0, 9, 2, 5.6, 'glass')], glass, frame, closed=False)
    # The vault, in white shells with glass between them.
    q = .56
    spans = [(-23.5, -17, shell), (-17, -12.5, glass), (-12.5, -6, shell), (-6, -1.5, glass), (-1.5, 5, shell), (5, 9.5, glass), (9.5, 16, shell), (16, 18.5, jade), (18.5, 24, shell)]
    for a, b, c in spans:
        barrel(0, a, b, 16.7, 6.8, c, q, 16, thick=.5 if c != glass else 0, hard=False, inner=ceil)
        if c == glass:
            for y in ((a+b)/2, a+.2, b-.2):
                arch(0, y, 16.55, 6.8, .3, .2, frame, q, 16)
    n = 16
    for i in range(0, n, 2):
        t0, t1 = (math.pi*(i+k)/n for k in (0, 2))
        p, s = [Vector((16.5*math.cos(t), 6.8+16.5*q*math.sin(t))) for t in (t0, t1)]
        m = (p+s)/2
        solid(m.x, .2, m.y, (s-p).length+.05, 47.4, .4, 0, 0, -math.degrees(math.atan2(s.y-p.y, s.x-p.x)))
    for y, out in ((y1-.1, 1), (y0+.1, -1)):
        fan(0, y, 16.2, 6.9, glass, q, 16, out)
        for x in (-10.6, -5.3, 0, 5.3, 10.6):
            h = 16.2*q*math.sqrt(1-(x/16.2)**2)
            box(x, y, 6.9+h/2, .22, .3, h, frame)
            solid(x, y, 6.9+h/2, 5.3, .2, h)
        box(0, y, 10.4, 27, .24, .2, frame)
    # The hall.
    for x, y, t in ((-7.2, 5, 90), (7.2, 5, 90), (-7.2, -8, 90), (7.2, -8, 90)):
        pump(x, y, FLOOR, t, 1.25)
        k = -1 if x < 0 else 1
        pipe([(x, y+.94*1.25, 2.9), (x, y+.94*1.25, 4.9), (x, y-5.6, 4.9), (x, y-5.6, -.2)], .42, jade, 10)
        solid(x, y-5.6, 2.3, .8, .8, 4.8)
    pipe([(-13.4, -20.6, 1.1), (13.4, -20.6, 1.1)], .7, shell, 12, hard=True)
    with fine():
        for x in (-9, -3, 3, 9):
            box(x, -20.6, .5, .5, 1.7, 1., frame)
    run = 4/math.tan(math.radians(SLOPE))
    for k in sides:
        x = k*13.9
        floor(rect(x, 0, 3.4, 43), 4, .3, deck, ceil, metal)
        stair_y = 9 if k > 0 else -14
        rail([(k*12.2, 21.4), (k*12.2, -21.4)], 4, ochre)
        with fine():
            for y in range(-18, 19, 6):
                box(k*12.4, y, 1.9, .25, .25, 3.7, frame)
        for y in range(-18, 19, 6):
            solid(k*12.4, y, 2, .3, .3, 3.9)
    # A bridge joins the galleries at the back; stairs at opposite ends.
    floor(rect(0, -16.6, 24.5, 2.4), 4, .3, deck, ceil, metal)
    rail([(-12.2, -15.4), (12.2, -15.4)], 4, ochre)
    rail([(-12.2, -17.8), (12.2, -17.8)], 4, ochre)
    fixed = []
    for s in fk._solids:                      # the railings open where the bridge and the stairs arrive
        c, h = s['center'], s['half']
        if abs(abs(c[0])-12.2) < .02 and h[0] <= .06 and h[2] > 10:
            k = -1 if c[0] > 0 else 1         # X is mirrored in the game
            gap = [(-17.8, -15.4)]+([(15.2, 17)] if k > 0 else [(-6.2, -4.4)])
            lo = -21.4
            for a, b in sorted(gap)+[(21.4, 21.4)]:
                if a-lo > .1:
                    fixed.append(dict(s, center=[c[0], c[1], round((a+lo)/2, 3)], half=[h[0], h[1], round((a-lo)/2, 3)]))
                lo = b
        else:
            fixed.append(s)
    fk._solids[:] = fixed
    stairs(12.2-.0-run, 16.1, FLOOR, 4, 90, metal, 1.6, ochre, 'lr')
    stairs(-12.2+run, -5.3, FLOOR, 4, 270, metal, 1.6, ochre, 'lr')
    # The roof: a stair from the gallery to the ridge walk.
    console(0, -13.4, FLOOR, 0, 3.6)
    counter(13.6, -9, 4, 3.4, 90)
    counter(-14.6, 8, 4, 3.4, 90)
    cases(-14.4, 18.5, FLOOR, 6, high=1.9)
    cases(-14.3, 16.6, FLOOR, -5)
    cases(4.6, 18.6, FLOOR, 10)
    cases(5.9, 17.2, FLOOR, -14, high=1.7)
    rack(-10.5, 12.5, FLOOR, 3.4, 0, 2.2, crop=False)
    rack(14.6, -17, FLOOR, 3.6, 90, 2.2, crop=False)
    lathe(0, -2, [(2.1, FLOOR), (2.1, 5.6), (1.5, 6.4), (0, 6.7)], shell, 16, hard=True)
    with fine():
        lathe(0, -2, [(2.14, 2.4), (2.14, 3)], jade, 16)
        for k in sides:
            for y in range(-18, 20, 9):
                box(k*7.5, y, 12.2, .4, 3.4, .1, strip)
    fk.point('bay', 0, 16.5, FLOOR, 0)
    for i, (x, y) in enumerate(((-4.6, 13), (4.6, 13), (-9, 19), (9.5, 18.5))):
        spot('stock.%d' % i, x, y, FLOOR, 0)
    for i, (x, y, t) in enumerate(((0, -11.8, 180), (4.6, 5, 90), (-4.6, -8, 270), (11.4, 0, 270))):
        spot('work.%d' % i, x, y, FLOOR, t)
    spot('post.0', 14, 12, 4, 270)
    spot('post.1', -14, -14, 4, 90)
    spot('capture', 0, 8, FLOOR, 0)
    spot('door', -11.5, y1+1.4, 0, 0)
    spot('door', 11, y0-1.4, 0, 180)
    plaque(0, y1+.02, 6, .3)
    for k in sides:
        s = [(k*16.9, y1-1, 0)]
        block(k*16.6, y1-1, -1.4, 7.1, 1.2, 1.6, shell)
        block(k*16.6, y0+1, -1.4, 7.1, 1.2, 1.6, shell)
        block(k*16.6, -1.2, -1.4, 7.1, 1.2, 1.6, shell)


@piece('Seed archive: a domed drum of cold vaults between a loading wing and a study wing')
def archive():
    # The drum in the middle, 24 across; the loading wing to the left of the front, the study to the right.
    drum = round_(0, 0, 12, 32, 0)
    base(drum)
    floor(drum, FLOOR, 1.4, slate)
    gate_ = [Opening(0, 12, 2.4, FLOOR, 2.8), Opening(0, -12, 1.8, FLOOR, 2.7), Opening(-12, 1, 2.2, FLOOR, 2.8), Opening(12, 1, 2.2, FLOOR, 2.8),
             Opening(-11.2, -4.5, 1.6, 4, 6.6), Opening(11.2, -4.5, 1.6, 4, 6.6)]
    high = [Opening(*polar(0, 0, 12, a)[:2], 1.1, 5.0, 9.2, 'glass') for a in range(20, 380, 20) if abs((a % 180)-0) > 25 and abs((a % 180)-180) > 25]
    wall(drum, FLOOR, 11, .5, shell, plaster, gate_+high, glass, frame)
    lip(drum, 11, .9)
    for a in (55, 125, 235, 305):
        rib(drum, nearest(drum, *polar(0, 0, 12, a)[:2]), 1.8, .5, 12.1)
    spin(0, 0, [(12.1, 11.6), (11.2, 13.2), (8.6, 14.9), (5, 15.9)], jade, 32)
    spin(0, 0, [(11.6, 10.9), (11, 13.0), (8.4, 14.6), (5, 15.6)], ceil, 32, flip=True)
    spin(0, 0, [(5, 15.5), (5.2, 15.9), (5.2, 16.5), (4.8, 16.6), (4.8, 15.5)], shell, 24)
    spin(0, 0, [(4.8, 16.4), (4, 17.6), (2.2, 18.4), (.3, 18.7)], glass, 24)
    for i in range(16):
        a = math.tau*i/16
        with fine():
            for (q0, h0), (q1, h1) in zip([(12.15, 11.7), (11.25, 13.3), (8.65, 15)], [(11.25, 13.3), (8.65, 15), (5.1, 16)]):
                bar((q0*math.cos(a), q0*math.sin(a), h0), (q1*math.cos(a), q1*math.sin(a), h1), .16, shell, 4)
    lay(drum, 11.2, 12)
    lay(round_(0, 0, 11, 16), 12, 14, ease=1)
    lay(round_(0, 0, 8, 12), 14, 16.4, ease=1)
    # The ring gallery and what is stored on it.
    ring = grow(drum, -.4)
    hole = rect(0, 0, 11, 11)
    oct_ = round_(0, 0, 6.6, 16, 0)
    cap(ring, 4, deck, True, [oct_])
    cap(ring, 3.7, ceil, False, [oct_])
    loft([[(x, y, 4) for x, y in oct_], [(x, y, 3.7) for x, y in oct_]], metal, smooth=False)
    for i in range(16):
        x, y, t = polar(0, 0, 9.3, 360*i/16+11.25)
        solid(x, y, 3.85, 4.5, 4.7+.8, .3, t)
    rail([*round_(0, 0, 6.7, 16, 0), (6.7, 0)], 4, ochre)
    run = 4/math.tan(math.radians(SLOPE))
    for i in range(12):
        a = 30*i+15
        if a in (165, 195, 345, 15):
            continue
        x, y, t = polar(0, 0, 10.6, a)
        rack(x, y, 4, 2.6, t, 2.3, .8, 2, crop=False)
    # The vault in the middle: a cold store one walks round.
    spin(0, 0, [(3.2, FLOOR), (3.2, 2.6), (2.6, 3.2), (1.2, 3.3), (.1, 3.3)], metal, 20)
    spin(0, 0, [(3.24, 1.6), (3.24, 2)], screen, 20)
    fk.disc_solid(0, 0, 3.2, FLOOR, 3.2, 10)
    sk.tube([(0, 0, 3.2), (0, 0, 14)], .5, metal, 10, smooth=True)
    for i in range(8):
        a = 45*i+22.5
        x, y, t = polar(0, 0, 8.2, a)
        rack(x, y, FLOOR, 2.8, t+90, 2.3, 1, 2, crop=False)
    lamps(drum, 3.66, 2.4, 5)
    lamps(drum, 10.8, .8, 4)
    # Wings.
    for k in sides:
        body = clip(round_rect(k*18.5, 2, 17, 21, 4.2, 1.8), k, 0, 11.6)
        side = open_part(body, k, 0, 11.6)
        base(body, part=side)
        floor(body, FLOOR, 1.4, slate)
        out = 27
        if k < 0:        # loading: one high room with a shelf round its back
            gaps = [Opening(-20, 12.5, 6, FLOOR, 4.95), Opening(-27, 3, 1.8, FLOOR, 2.7), Opening(-11.6, 1, 2.6, FLOOR, 2.9), Opening(-11.6, -4.5, 1.9, 4, 6.7)]
            wall(body, FLOOR, 7.6, .4, shell, plaster, gaps+[Opening(-27, -2, 4, 5.1, 6.6, 'open'), Opening(-20, 12.5, 7, 5.5, 6.9, 'glass'), Opening(-18, -8.5, 4, 1.1, 2.5, 'open')], glass, frame)
            floor(rect(-19.4, -5, 15, 6.4), 4, .3, deck, ceil, metal)
            rail([(-26.6, -1.8), (-15.2-.1, -1.8)], 4, ochre)
            rail([(-13.2, -1.8), (-12, -1.8)], 4, ochre)
            stairs(-14.3, -1.8+run, FLOOR, 4, 180, metal, 1.6, ochre, 'lr')
            fk.point('bay', -20, 7.8, FLOOR, 0)
            for i, (x, y) in enumerate(((-25, 9), (-15.2, 9.4), (-25, 5.8), (-22.6, -5))):
                spot('stock.%d' % i, x, y, FLOOR, 0)
            cases(-25, -6.4, FLOOR, 5, high=1.9)
            cases(-15.4, 6.6, FLOOR, 15)
            cases(-17, -4.4, FLOOR, 4, high=1.9)
            counter(-22, -6.6, 4, 3.4, 0)
            level = 7.6
        else:            # the study: two floors
            gaps = [Opening(27, 4, 1.8, FLOOR, 2.7), Opening(19, 12.5, 1.8, FLOOR, 2.7), Opening(11.6, 1, 2.6, FLOOR, 2.9)]
            storey(body, FLOOR, 4-FLOOR, gaps, 1.02, 3)
            storey(body, 4, 3.6, [Opening(11.6, -4.5, 1.9, 4, 6.7), Opening(24, -8.5, 3, 5.1, 6.6, 'open')], 1.05, 2.8)
            hole, _ = flight(20.8, -4.2, FLOOR, 4, 0, c=stone)
            hole2, _ = flight(23.4, 4.5, 4, 7.6, 180, c=stone)
            floor(grow(body, -.05), 4, .35, slate, ceil, holes=[hole])
            well(hole, 4, 0)
            lamps(body, 3.62, 3, 5)
            for x, y, t, z in ((15, -5, 0, FLOOR), (15, 7.6, 90, FLOOR), (24.4, 8.4, 45, FLOOR), (15.4, 8, 0, 4), (17.4, 1, 90, 4)):
                counter(x, y, z, 3.2, t)
            rack(17, 1.6, FLOOR, 3.4, 90, 2.2)
            rack(24.2, -3.6, FLOOR, 3.0, 90, 2.2)
            level = 7.6
        lip(body, level, 1.1, part=side)
        if k > 0:
            lip(body, 4, .3, part=side)
        floor(grow(body, -.05), level, .35, moss, ceil, holes=[hole2] if k > 0 else ())
        if k > 0:
            well(hole2, level, 180)
        parapet(body, level)
        lamps(body, level-.38, 3, 5)
        rooftop(body, level, 1.5, r=.7)
        rib(body, nearest(body, k*27, 7.2), 1.6, .4, level+1.3)
        vent(k*19, 5, level, 0, 2.6, 1.8, 1.4)
        vent(k*(17 if k < 0 else 16.4), -4, level, 90, 2, 1.6, 1.9)
    for i, (x, y, t) in enumerate(((5.2, 0, 90), (15, -3.8, 180), (15.4, 6.8, 180), (-22, -5.4, 180))):
        spot('work.%d' % i, x, y, FLOOR if i < 2 else 4, t)
    spot('capture', 0, 5, FLOOR, 0)
    spot('door', 0, 13.4, 0, 0)
    spot('door', 0, -13.4, 0, 180)
    spot('door', 28.4, 4, 0, 90)
    spot('roof', 19, -1, 7.6, 0)
    spot('post.0', 24, 9, 7.6, 0)
    plaque(0, 12.02, 4.1, .34)
    for x in sides:
        for y in (13.6, 15.4):
            lathe(x*2.6, y, [(.55, -.5), (.6, .5), (.5, .55)], shell, 10, hard=True)
            plant(x*2.6, y, .5, .55, 'fern', 3, .9)


@piece('Nursery: four low vaults over seedling tables, with a potting hall and a truck bay')
def nursery():
    # 44 wide, 26 deep: vaults of 11 m side by side, shell and glass in turns.
    y0, y1 = -13, 13
    floor(rect(0, 0, 44, 26), FLOOR, 1.5, slate, None, stone)
    front = [Opening(-16.5, y1, 6, FLOOR, 4.95), Opening(-3.2, y1, 2.2, FLOOR, 2.7), Opening(16.5, y1, 1.8, FLOOR, 2.7)]
    open_ = [Opening(-8, y1, 3.4, 1.1, 2.4, 'open'), Opening(4.8, y1, 5, 1.1, 2.8, 'glass'), Opening(11, y1, 3, 1.1, 2.4, 'open'), Opening(20, y1, 2.4, 1.1, 2.8, 'glass')]
    wall([(22, y1), (-22, y1)], FLOOR, 5.4, .4, shell, plaster, front+open_, glass, frame, closed=False)
    back = [Opening(8, y0, 1.8, FLOOR, 2.7), Opening(-9, y0, 5, 1.1, 2.8, 'glass'), Opening(-17, y0, 3, 1.1, 2.4, 'open'), Opening(16.5, y0, 5, 1.1, 2.8, 'glass')]
    wall([(-22, y0), (22, y0)], FLOOR, 5.4, .4, shell, plaster, back, glass, frame, closed=False)
    wall([(22, y0), (22, y1)], FLOOR, 5.4, .4, jade, plaster, [Opening(22, -7, 1.8, FLOOR, 2.7), Opening(22, 4, 6, 1.1, 2.8, 'glass')], glass, frame, closed=False)
    wall([(-22, y1), (-22, y0)], FLOOR, 5.4, .4, jade, plaster, [Opening(-22, -8, 1.8, FLOOR, 2.7)], glass, frame, closed=False)
    for i, x in enumerate((-16.5, -5.5, 5.5, 16.5)):
        c = shell if i in (0, 2) else glass
        r, q = 5.5, .5
        barrel(x, y0-1.2, y1+1.6, r, 5.3, c, q, 10, thick=.35 if c == shell else 0, inner=ceil)
        for y in ((y0-1.0, y1+1.4) if c == shell else (y0-1.1, -8, -3, 2, 7, y1+1.5)):
            arch(x, y, r+.04, 5.3, .35 if c == shell else .2, .5 if c == shell else .22, jade if c == shell else frame, q, 10)
        for y, o in ((y1-.1, 1), (y0+.1, -1)):
            fan(x, y, r-.3, 5.35, glass, q, 10, o)
        with fine():
            for y in (-6, 5):
                box(x, y, 7.6, .24, 5, .08, strip if c == shell else cool)
    for x in (-22, -11, 0, 11, 22):
        box(x, .2, 5.3, .7, 28.6, .5, shell)
    for x in (-11, 0, 11):
        for y in (-8.5, 0, 8.5):
            box(x, y, 2.6, .5, .5, 5.1, frame)
            solid(x, y, 2.6, .5, .5, 5.2)
    # A partition with two doors shuts the bay off; over it a shelf with the way to the roof lights.
    wall([(-11, -12.8), (-11, 12.8)], FLOOR, 4, .25, plaster, plaster, [Opening(-11, 5, 3, FLOOR, 2.9), Opening(-11, -9.6, 1.8, FLOOR, 2.7)], glass, frame, closed=False)
    floor(rect(-16.6, -7.6, 11, 10.6), 4, .3, deck, ceil, metal)
    run = 4/math.tan(math.radians(SLOPE))
    rail([(-21.8, -2.4), (-13.4, -2.4)], 4, ochre)
    stairs(-12.3, -2.3+run, FLOOR, 4, 180, metal, 1.6, ochre, 'r')
    floor(rect(-2, -11.6, 18, 2.4), 4, .3, deck, ceil, metal)
    rail([(-11.2, -10.4), (7, -10.4), (7, -12.7)], 4, ochre)
    stairs(-.4-1.4, -9.2+run+1.2-2.4+1.2, FLOOR, 4, 180, metal, 1.6, ochre, 'lr') if False else None
    counter(-18, -11.6, 4, 3.6, 0)
    rack(-20, -5.4, 4, 3.4, 90, 2.1)
    # Tables of seedlings, broken by racks.
    for i, x in enumerate((-8, -3, 3, 8, 14, 19)):
        for j, y in enumerate((8.6, 3.2, -2.2, -7.2)):
            if (x, y) in ((8, -7.2), (-3, 8.6)) or (i == 5 and j == 3):
                continue
            if (i*2+j) % 5 == 2:
                rack(x, y, FLOOR, 3.6, 90, 2.1, 1.0)
                continue
            s = Set(x, y, FLOOR, 90)
            with fine():
                s.box(0, 0, .85, 3.8, 1.7, .1, metal)
                for a, b in ((-1.6, -.6), (1.6, -.6), (1.6, .6), (-1.6, .6)):
                    s.box(a, b, .4, .1, .1, .8, frame)
                s.box(0, 0, .95, 3.6, 1.5, .1, soil)
                s.box(0, 0, .35, 3.4, 1.4, .06, wood)
            s.solid(0, 0, 0, 1.05, 3.8, 1.7)
            for a in range(4):
                for b in sides:
                    p = s.at(-1.3+.87*a, b*.38)
                    plant(p.x, p.y, FLOOR+1, .34, ('salad', 'fern')[(i+j) % 2], 2, .5)
    fk.point('bay', -16.5, 7.4, FLOOR, 0)
    for i, (x, y) in enumerate(((-21, 1), (-21, 3.4), (-13, 10.8), (-18.4, -4))):
        spot('stock.%d' % i, x, y, FLOOR, 0)
    cases(-20.8, -10.6, FLOOR, 6, high=1.9)
    cases(-20.8, 10.4, FLOOR, -9)
    counter(-15.4, -11.8, FLOOR, 3.6, 0)
    for i, (x, y, t) in enumerate(((-5.5, 3, 90), (5.5, -2, 270), (11, 6, 90))):
        spot('work.%d' % i, x, y, FLOOR, t)
    spot('post.0', -15, -3.4, 4, 0)
    spot('door', -3.2, 14.4, 0, 0)
    spot('door', 8, -14.4, 0, 180)
    spot('door', 23.4, -7, 0, 90)
    plaque(-9.4, y1+.02, 4.2, .28)


@piece('Terminal: a broad glazed vault on the square, where people wait for the shuttle')
def terminal():
    # 38 wide, 24 deep, open to the front through three doors.
    r, q, y0, y1 = 19, .52, -12, 12
    floor(rect(0, 0, 38, 24), FLOOR, 1.5, pave, None, stone)
    for a, b, c in ((-14, -10.5, shell), (-10.5, -7, jade), (-7, -2, shell), (-2, 3, glass), (3, 8, shell), (8, 10.5, jade), (10.5, 14.5, shell)):
        barrel(0, a, b, r+.5, 1.2, c, q*1.04, 18, thick=.5 if c != glass else 0, hard=False, inner=ceil)
        if c == glass:
            for y in (a+.2, (a+b)/2, b-.2):
                arch(0, y, r+.35, 1.2, .3, .24, frame, q*1.04, 18)
    n = 18
    for i in range(0, n, 2):
        t0, t1 = (math.pi*(i+k)/n for k in (0, 2))
        p, s = [Vector(((r+.3)*math.cos(t), 1.2+(r+.3)*q*1.04*math.sin(t))) for t in (t0, t1)]
        m = (p+s)/2
        solid(m.x, .25, m.y, (s-p).length+.05, 28.5, .45, 0, 0, -math.degrees(math.atan2(s.y-p.y, s.x-p.x)))
    for k in sides:
        x = k*19.2
        block(x, .25, -1.4, 1.4, .8, 28.4, stone)
    def h(x):
        return 1.2+r*q*1.04*math.sqrt(max(0, 1-(x/(r+.1))**2))
    # The glazed ends: panes between posts, doors left open.
    for y, o, gaps in ((y1, 1, ((-7, 3.2), (0, 3.2), (7, 3.2))), (y0, -1, ((-9.6, 2), (9.6, 2)))):
        cuts = sorted({-18, -13.5, 13.5, 18, *(g[0]+k*g[1]/2 for g in gaps for k in sides), -3.5, 3.5})
        for a, b in zip(cuts, cuts[1:]):
            m = (a+b)/2
            door = any(abs(m-g[0]) < g[1]/2 for g in gaps)
            lo = 3 if door else FLOOR
            face([(a, y, lo), (b, y, lo), (b, y, h(b)), (a, y, h(a))], glass, (0, o, 0))
            solid(m, y, (lo+h(m))/2, b-a, .2, h(m)-lo)
            if door:
                box(m, y+o*.7, 3.1, b-a+.8, 1.7, .2, jade, bevel=.05)
                box(m, y+o*.7, 2.98, b-a, .2, .05, warm)
        for x in cuts:
            box(x, y, h(x)/2, .2, .36, h(x), frame)
        for z in (3, 6.4, 9.2):
            w = 2*(r+.1)*math.sqrt(max(0, 1-((z-1.2)/(r*q*1.04))**2))
            box(0, y, z, w-.4, .24, .16, frame)
    # Inside: a gallery on the back, desks, seats, green.
    floor(rect(0, -8.6, 26, 5.4), 4, .3, wood, ceil, shell)
    run = 4/math.tan(math.radians(SLOPE))
    rail([(-11.2, -5.9), (11.2, -5.9)], 4, ochre, posts=frame)
    rail([(-13, -5.9), (-13, -11.2)], 4, ochre)
    rail([(13, -5.9), (13, -11.2)], 4, ochre)
    for k in sides:
        stairs(k*12.1, -5.9+run, FLOOR, 4, 180, stone, 1.6, ochre, 'lr')
        for x in (3.4, 9.6):
            box(k*x, -6.2, 1.9, .4, .4, 3.7, shell)
            solid(k*x, -6.2, 1.9, .4, .4, 3.8)
    for x, y in ((-6, 1.5), (6, 1.5), (0, -2.2)):
        lathe(x, y, [(1.9, FLOOR), (1.9, .5), (1.4, .55), (1.4, 1.0), (1.3, 1.0)], wood, 14, hard=True)
        for i in range(4):
            plant(x+.6*math.cos(i*1.6), y+.6*math.sin(i*1.6), .95, .8, ('fern', 'bough')[i % 2], 2, 1.5)
    counter(-3.4, -9.8, FLOOR, 4, 0)
    counter(3.4, -9.8, FLOOR, 4, 0)
    counter(0, -10.6, 4, 5, 0)
    for k in sides:
        for y in (3, 7):
            s = Set(k*14.4, y, FLOOR, 90)
            with fine():
                s.box(0, 0, .45, 3, .9, .1, wood)
                s.box(0, 0, .2, 2.6, .5, .4, shell)
                s.box(0, -.4, .8, 3, .08, .6, wood)
            s.solid(0, 0, 0, .95, 3, .9)
        cases(k*15.8, -3, FLOOR, 8*k)
    with fine():
        for x in (-8, 0, 8):
            for y in (-6, 5):
                box(x, y, h(x)-.75, .3, 4, .08, strip)
    box(0, y1+.5, 7.8, 9.4, .2, 2, jade)
    letters('RAINWELL', 0, y1+.6, 7.8, 1.6, 0, shell)
    plaque(-0, y1+.12, 5, .32)
    for i, (x, y, t) in enumerate(((-3.4, -10.9, 0), (3.4, -10.9, 0), (0, -9.4, 180))):
        spot('work.%d' % i, x, y, FLOOR if i < 2 else 4, t)
    spot('door', 0, 14, 0, 0)
    spot('door', 9.6, -13.6, 0, 180)
    spot('post.0', 0, -7, 4, 0)
