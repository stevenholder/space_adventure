# Part of frontier_assembly.py: what the posts, depots and towns outside Rainwell have (#546).

deep = fk.paint('Lake water', '1d4560', .1)              # as the world's own water, not to be seen through
pollen = fk.paint('Pollen', 'e2b43c', .8)
veil = fk.paint('Pollen gauze', 'ecd98c', .7, alpha=.45)
sprout = fk.paint('Young green', '7fb54a', .7, light=.25)
amber = fk.paint('Seed light', 'ffb64e', .4, light=1.3)
spore = fk.paint('Spore light', 'd9f08a', .4, light=1.6)
rust = fk.paint('Worn ochre', 'b8702c', tex='plate')
mud = fk.paint('Splashed concrete', '8f8570', tex='concrete')
plank = fk.paint('Weathered plank', 'a99880', tex='timber', span=9)
straw = fk.paint('Dry reed', 'b99b5c', .9, tex='cloth')


def blade(pts, side, wide, c=shell, under=shade, thick=.34, droop=.2, hard=True, edge=jade):
    """A white petal: a curved strip along pts, whose edges hang a little; wide is its width at each point."""
    pts, side = [Vector(p) for p in pts], Vector(side).normalized()
    prof = ((-.5, -1), (-.3, -.36), (0, 0), (.3, -.36), (.5, -1))
    top, low = [], []
    for i, p in enumerate(pts):
        t = (pts[min(i+1, len(pts)-1)]-pts[max(i-1, 0)]).normalized()
        up, w = side.cross(t).normalized(), wide[i]
        top.append([p+side*a*w+up*b*droop*w for a, b in prof])
        low.append([p+side*a*w*(.96 if abs(a) == .5 else 1)+up*(b*droop*w-thick*(1.15-abs(a)*1.5)) for a, b in prof])
    loft(top, c, closed=False)
    loft(low, under, closed=False, flip=True)
    for k in (0, 4):
        loft([[a[k], b[k]] for a, b in zip(top, low)], edge, closed=False, flip=k == 0)
    for i, o in ((0, -1), (-1, 1)):
        t = (pts[1]-pts[0]) if i == 0 else (pts[-1]-pts[-2])
        face([*top[i], *reversed(low[i])], edge, t*o)
    if hard:
        for a, b, w, v in zip(pts, pts[1:], wide, wide[1:]):
            beam(a, b, (w+v)*.44, .3)


def beam(a, b, w, h, kind='box'):
    """The solid of something that runs from a to b."""
    a, b = Vector(a), Vector(b)
    v = b-a
    m, flat = (a+b)/2, math.hypot(v.x, v.y)
    solid(*m, w, v.length+.04, h, math.degrees(math.atan2(v.x, v.y)) if flat > 1e-4 else 0, math.degrees(math.atan2(v.z, flat)), kind=kind)


def hoop(x, y, z, r, wide, deep, c, inner=None, a=0, b=360, n=40, hard=True):
    """A ring of square section that stands across Y, from angle a to b counter-clockwise from +X."""
    inner = inner or c
    ang = [math.radians(a+(b-a)*i/n) for i in range(n+1)]
    def ring(yy, q):
        return [(x+q*math.cos(t), yy, z+q*math.sin(t)) for t in ang]
    p, q, o, i = y-deep/2, y+deep/2, r+wide/2, r-wide/2
    loft([ring(p, o), ring(q, o)], c, closed=False, flip=True, over=True)
    loft([ring(p, i), ring(q, i)], inner, closed=False, over=True)
    loft([ring(p, i), ring(p, o)], c, closed=False, smooth=False, flip=True)
    loft([ring(q, i), ring(q, o)], c, closed=False, smooth=False)
    if hard:
        for s, t in zip(ang[::2], ang[2::2]):
            u, v = [Vector((x+r*math.cos(k), y, z+r*math.sin(k))) for k in (s, t)]
            m, d = (u+v)/2, v-u
            solid(*m, d.length+.1, deep, wide, 0, 0, -math.degrees(math.atan2(d.z, d.x)))


def climb(x, y, z0, turns, c=metal, side=6.4, rise=3., well_=True):
    """Stairs round a square well, one flight along each side, and a landing at each corner; ends at z0+turns*rise."""
    run, w = rise/math.tan(math.radians(SLOPE)), 1.6
    h = side/2
    for i in range(turns):
        t = -90*i
        d, r = Vector(way(t)), Vector(way(t+90))
        # Along the right side of the square, seen from its middle.
        foot = Vector((x, y))+r*(h-w/2)-d*run/2
        z = z0+rise*i
        stairs(foot.x, foot.y, z, z+rise, t, c, w, ochre, 'l' if i % 1 else 'lr')
        head = foot+d*run
        m = Vector((x, y))+r*(h-w/2)+d*((h+run/2)/2)
        long = h-run/2
        if i < turns-1:
            box(m.x, m.y, z+rise-.08, w+.1, long+.06, .16, deck, t, hard=True)
            if h-w-run/2 > .05:                           # a wide well: the landing reaches round to the next flight
                m = Vector((x, y))+r*((h-w+run/2)/2)+d*(h-w/2)
                box(m.x, m.y, z+rise-.08, h-w-run/2+.1, w+.1, .16, deck, t, hard=True)
            e = Vector((x, y))+r*h+d*(run/2)
            f = Vector((x, y))+r*h+d*h
            g = Vector((x, y))-r*(-h+w)+d*h
            rail([tuple(e), tuple(f), tuple(g)], z+rise, ochre)
    t = -90*(turns-1)
    d, r = Vector(way(t)), Vector(way(t+90))
    return Vector((x, y))+r*(h-w/2)+d*run/2, t


def jar(x, y, z, h=1.7, r=.4, lit=spore, n=10, soft=False):
    """A glass cylinder on a steel foot with something alight growing in it."""
    lathe(x, y, [(r+.06, z), (r+.06, z+.2), (r, z+.24)], frame, n)
    spin(x, y, [(r, z+.22), (r, z+h-.18)], glass, n)
    lathe(x, y, [(r+.05, z+h-.2), (r+.05, z+h-.06), (.16, z+h)], metal, n)
    for i, (q, k) in enumerate(((.24, .14), (.52, .22), (.78, .15))):
        a, b = x+.05*math.sin(i*2+x), y+.05*math.cos(i*3+y)
        if soft:
            lathe(a, b, [(.03, z+h*(q-.17)), (r*k*2.2, z+h*(q-.1)), (r*k*3, z+h*(q+.01)), (r*k*1.7, z+h*(q+.1)), (.02, z+h*(q+.18))], lit, 6)
        else:
            lathe(a, b, [(.02, z+h*(q-.16)), (r*k*3, z+h*q), (.02, z+h*(q+.17))], lit, 6)


# ---- marks and small things ------------------------------------------------------------------------

@piece('Banner of the owner on a leaning mast, 8 m', 800)
def banner():
    lathe(0, 0, [(.55, -.6), (.5, .35), (.2, .5)], stone, 10)
    solid(0, 0, .1, .8, .8, 1)
    sk.tube([(0, 0, .3), (0, 0, 5), (0, .25, 7.4), (0, .8, 8.2)], .085, shell, 7, smooth=True)
    solid(0, 0, 3.6, .2, .2, 6.2)
    bar((0, .1, 7.2), (0, 2.1, 7.35), .045, metal, 5)
    bar((0, .1, 2.6), (0, 1.7, 2.6), .035, metal, 5)
    with mark('banner'):
        rows = [[(.1*math.sin(3*v+k), .12+(1.85-.28*v)*k/3, 7.2-4.6*v+.04*k) for k in range(4)] for v in (0, .25, .5, .75, 1)]
        for o in (1, -1):
            loft([[(x+.012*o, y, z) for x, y, z in r] for r in rows], jade, closed=False, flip=o > 0)
        for o in sides:
            moon(.16*o+.02, .98, 5.6, .36, 90*o)


@piece('Reed walk: 8 m of deck on piles, for water', 1500)
def boardwalk():
    for i in range(16):
        box(-3.75+.5*i, rng.uniform(-.04, .04), -.05+rng.uniform(-.008, .008), .46, 2.7, .1, plank)
    for y in (-.95, .95):
        box(0, y, -.22, 8, .16, .24, plank)
    solid(0, 0, -.15, 8.02, 2.6, .3)
    for x in (-3.6, 0, 3.6):
        for k in sides:
            lathe(x+rng.uniform(-.05, .05), k*1.33, [(.13, -5), (.12, 1.02), (.15, 1.04), (.13, 1.14)], bark, 7)
        box(x, 0, -.42, .16, 2.7, .18, plank)
    for k in sides:
        for z in (1.0, .55):
            for a in (-3.6, 0):
                m = [(a+3.6*i/4, k*1.33, z-.09*math.sin(math.pi*i/4)) for i in range(5)]
                sk.tube(m, .032, straw, 4)
        solid(0, k*1.33, .5, 8, .12, 1.1)
    x, y = -3.6, 1.33
    with fine():
        bar((x, y, 1.1), (x, y, 2.5), .05, wood, 5)
        bar((x, y, 2.4), (x, y-.5, 2.5), .03, frame, 4)
        lathe(x, y-.5, [(.05, 2.1), (.13, 2.16), (.13, 2.34), (.16, 2.36), (.02, 2.46)], amber, 7)


def raft(open_):
    """A platform of 6 m on piles; open_: the sides without a railing (n, s, e, w)."""
    for i in range(12):
        box(0, -2.75+.5*i, -.05, 6, .46, .1, plank)
    for x in (-2.4, 0, 2.4):
        box(x, 0, -.22, .16, 6, .24, plank)
    solid(0, 0, -.15, 6, 6, .3)
    for x in sides:
        for y in sides:
            lathe(x*2.85, y*2.85, [(.15, -5), (.14, 1.05), (.17, 1.07), (.14, 1.18)], bark, 7)
            solid(x*2.85, y*2.85, .5, .3, .3, 1.3)
    for key, a, b in (('n', (-2.85, 2.85), (2.85, 2.85)), ('s', (-2.85, -2.85), (2.85, -2.85)), ('e', (2.85, -2.85), (2.85, 2.85)), ('w', (-2.85, -2.85), (-2.85, 2.85))):
        if key in open_:
            continue
        for z in (1.0, .55):
            bar((*a, z), (*b, z), .035, straw, 4)
        solid((a[0]+b[0])/2, (a[1]+b[1])/2, .5, *((5.7, .12) if key in 'ns' else (.12, 5.7)), 1.1)


@piece('Reed walk: a platform at a corner, with baskets and nets', 1500)
def boardwalk_bend():
    raft('nw')
    for x, y in ((1.9, -1.9), (2.1, -.9)):
        lathe(x, y, [(.34, 0), (.42, .5), (.36, .52), (.3, .1)], straw, 9)
    plant(1.9, -1.9, .3, .4, 'reed', 2, .9)
    solid(2, -1.4, .3, .8, 1.8, .6)


@piece('Reed walk: a platform where a way comes in, with a bench and samples', 1800)
def boardwalk_tee():
    raft('nwe')
    box(0, -2.3, .45, 3.4, .5, .08, plank)
    for x in (-1.4, 1.4):
        box(x, -2.3, .22, .12, .42, .42, plank)
    solid(0, -2.3, .25, 3.4, .5, .5)
    s = Set(2.2, 1.9, 0, 0)
    s.box(0, 0, .3, .7, .7, .6, metal, .04)
    s.solid(0, 0, 0, .6, .7, .7)
    for i in range(3):
        lathe(2.0+.2*i, 1.9, [(.06, .6), (.06, .82), (.02, .84)], amber, 6)
    spot('work.0', 1.2, 1.6, 0, 90)


def ivy(x, y, z, w, turn=0., lean=0.):
    """A climber on a wall that looks towards turn and leans back by lean metres a metre."""
    d, c = way(turn), math.cos(math.radians(turn))
    card((x+d[0]*.06, y+d[1]*.06, z), (-d[0]*lean*1.6, -d[1]*lean*1.6, 1.6), (-w*c, w*math.sin(math.radians(turn)), 0), 'ivy', sprig, lit=(d[0], d[1], .15), flat=True)


def rampart_(x0=-4., x1=4.):
    """A living wall: battered shell outside with a planted shelf, a walk behind its top."""
    l, m = x1-x0, (x0+x1)/2
    prof = [(1.5, -1.2), (1.35, .75), (1.0, .8), (.72, 3.05), (.62, 3.15), (.34, 3.15), (.34, 1.9), (-1.6, 1.9), (-1.6, 1.62), (-1.35, 1.6), (-1.2, -1.2)]
    cs = [mud, shell, shell, shell, shell, shell, deck, metal, shade, stone]
    for (a, z0), (b, z1), c in zip(prof, prof[1:], cs):
        n = (0, z1-z0, a-b)
        face([(x0, a, z0), (x1, a, z0), (x1, b, z1), (x0, b, z1)], c, n, uv=[(x0, z0+a), (x1, z0+a), (x1, z1+b), (x0, z1+b)])
    for x, o in ((x0, -1), (x1, 1)):
        face([(x, a, z) for a, z in prof], shell, (o, 0, 0))
    box(m, .98, 2.0, l, .06, .16, jade, tilt=0)
    solid(m, 0.15, .25, l, 2.5, 2.9)
    solid(m, .6, 2.4, l, .56, 1.5)
    solid(m, -1.0, 1.76, l, 1.2, .28)
    box(m, 1.62, .32, l-.3, .5, .9, stone, bevel=.04)
    solid(m, 1.62, .3, l, .5, .9)
    for i in range(round(l/.9)):
        x = x0+.5+(l-1)*i/max(1, round(l/.9)-1)
        plant(x, 1.6, .72, rng.uniform(.4, .6), rng.choice(('fern', 'bough', 'fern', 'reed')), 2, rng.uniform(.7, 1.3))
        if rng.random() < .45:
            ivy(x, .97, 1.05, 1.5, 0, .125)
    for x in (x0+.05, x1-.05):
        box(x, .56, 3.2, .3, .66, .12, jade)


@piece('Living wall, 8 m: 3 m high, planted outside, with a walk to fire from', 2200)
def rampart():
    rampart_()
    rail([(-4, -1.55), (4, -1.55)], 1.9, ochre)
    with fine():
        box(1.5, -1.62, 1.35, 1.2, .1, .12, warm)
    s = Set(-2.6, -.4, 1.9, 0)
    s.box(0, .35, .2, .8, .4, .4, jade, .04)


@piece('Living wall, 8 m, with the stairs up to its walk', 2200)
def rampart_steps():
    rampart_()
    run = 1.9/math.tan(math.radians(SLOPE))
    stairs(0, -1.6-run, 0, 1.9, 0, stone, 1.8, ochre, 'lr', True)
    rail([(-4, -1.55), (-.95, -1.55)], 1.9, ochre)
    rail([(.95, -1.55), (4, -1.55)], 1.9, ochre)
    spot('post.0', 2.2, -.6, 1.9, 0)


@piece('Pier at the end of a living wall, with a lamp', 700)
def rampart_end():
    fk.tier(0, 0, -1.2, 3.9, 2.0, 3.6, 1.5, 2.2, shell)
    box(0, 0, 4.0, 1.7, 2.4, .22, jade, bevel=.05)
    lathe(0, 0, [(.4, 4.1), (.4, 4.5), (.5, 4.52), (.05, 4.75)], warm, 10)
    box(0, 0, .3, 2.1, 3.65, .5, mud)


@piece('Cases, sacks and a jack left in the open', 2000)
def crates():
    cases(-1.1, .2, 0, 4, 1.25, 1.9, shell)
    cases(.4, -.1, 0, -7, 1.25, 1.1, jade)
    cases(1.8, .3, 0, 12, 1.2, .62, shell)
    with fine():
        for i, (x, y, z) in enumerate(((1.6, .1, .78), (2.0, .5, .78), (1.8, .28, .98), (.3, -.1, 1.24))):
            box(x, y, z, .75, .42, .22, canvas, 30*i, bevel=.07)
        box(.3, 1.3, .12, .5, 1.3, .1, rust)
        for k in sides:
            box(.3+k*.17, 1.5, .1, .14, 1.1, .1, rust)
        bar((.3, .75, .1), (.3, .45, 1.15), .03, frame, 5)


@piece('Potting bench: seed jars, trays and herbs that dry under a lamp', 2600)
def potting():
    for x in (-1.7, 1.7):
        bar((x, -.5, -.2), (x, -.5, 2.7), .06, wood, 6)
        bar((x, .7, -.2), (x, .7, 2.5), .06, wood, 6)
    box(0, .1, 2.68, 4.1, 1.9, .06, canvas, tilt=-9)
    box(0, -.1, .92, 3.4, .95, .08, wood)
    box(0, -.1, .3, 3.2, .8, .06, wood)
    for x in (-1.5, 0, 1.5):
        for y in (-.45, .25):
            box(x, y, .45, .09, .09, .9, wood)
    solid(0, -.1, .5, 3.4, .95, 1.0)
    for x in (-1.7, 1.7):
        solid(x, .1, 1.3, .14, 1.4, 2.6)
    with fine():
        for i in range(7):
            x = -1.5+.2*i
            lathe(x, -.35, [(.08, .96), (.08, 1.2), (.05, 1.22), (.05, 1.27)], (amber, glass, straw)[i % 3], 7)
        for i in range(3):
            box(.5+.42*i, -.1, 1.02, .38, .6, .1, jade)
            plant(.5+.42*i, -.1, 1.04, .22, 'salad', 2, .3)
        lathe(-.35, .1, [(.1, .96), (.26, 1.1), (.24, 1.1)], straw, 10)
        for i in range(6):
            x = -1.4+.55*i
            plant(x, .45, 2.4, .16, 'reed', 2, -.75, None)
        bar((0, -.1, 2.7), (0, -.1, 2.15), .015, frame, 3)
        lathe(0, -.1, [(.26, 2.0), (.1, 2.15)], jade, 10)
        lathe(0, -.1, [(.0, 1.96), (.12, 2.02)], warm, 8)
        for i in range(3):
            box(-1.1+1.0*i, -.1, .45, .7, .6, .26, (shell, wood, jade)[i])
    spot('work.0', .2, 1.0, 0, 180)


@piece('Trolley of seedlings', 1200)
def trolley():
    for x in sides:
        for y in sides:
            bar((x*.8, y*.33, .14), (x*.8, y*.33, 1.65), .025, metal, 4)
            lathe(x*.8, y*.33, [(.05, .0), (.09, .06), (.05, .14)], frame, 6)
    for z in (.3, .85, 1.4):
        box(0, 0, z, 1.7, .74, .05, metal)
        for i in range(4):
            plant(-.6+.4*i, 0, z+.03, .24, 'salad' if z < 1 else 'fern', 2, .36)
    solid(0, 0, .8, 1.75, .8, 1.6)


@piece('Reed screens: bundles that dry on a frame, 5 m', 1200)
def drying():
    for x in (-2.4, 0, 2.4):
        bar((x, -.55, -.2), (x, 0, 2.25), .05, wood, 5)
        bar((x, .55, -.2), (x, 0, 2.25), .05, wood, 5)
    bar((-2.6, 0, 2.2), (2.6, 0, 2.2), .05, wood, 5)
    n = 13
    for i in range(n):
        x = -2.3+4.6*i/(n-1)
        lathe(x, .12*(-1)**i, [(.05, 2.24), (.1, 2.05), (.17, 1.2), (.2+.05*math.sin(i*2), .45)], straw, 6)
    solid(0, 0, 1.2, 5, .5, 2.2)


@piece('Awning on poles, for a crew at work', 1500)
def awning():
    w, d, n = 2.7, 2.2, 6
    for up in (1, -1):
        loft([[(w*(2*i/n-1), d*(2*j/4-1), 2.75+.25*j/2-.35*(1-(2*i/n-1)**2)*.7+.015*up) for i in range(n+1)] for j in range(5)], canvas, closed=False, flip=up < 0)
    for x in sides:
        for y, h in ((-1, 2.8), (1, 3.3)):
            bar((x*w, y*d, -.3), (x*w, y*d, h), .06, wood, 6)
            solid(x*w, y*d, 1.4, .16, .16, 3)
            with fine():
                bar((x*w, y*d, h-.1), (x*(w+.9), y*(d+.5), -.05), .012, straw, 3)
    with fine():
        bar((0, 0, 2.85), (0, 0, 2.4), .015, frame, 3)
        lathe(0, 0, [(.24, 2.25), (.09, 2.42)], jade, 9)
        lathe(0, 0, [(.0, 2.2), (.12, 2.27)], warm, 8)


@piece('Weighing desk: where freight is bought and sold', 2500)
def desk():
    s = Set(0, 0, 0, 0)
    block(0, 0, -.3, 1.05, 3.6, .9, shell, bevel=.08)
    box(0, .02, 1.09, 3.8, 1.1, .08, wood)
    box(0, .46, .62, 3.4, .04, .3, jade)
    for x in sides:
        bar((x*1.75, -.35, 0), (x*1.75, -.35, 2.8), .06, frame, 6)
        solid(x*1.75, -.35, 1.4, .16, .16, 2.8)
    box(0, .1, 2.85, 4.2, 2.0, .1, jade, tilt=-7, bevel=.03)
    solid(0, .1, 2.85, 4.2, 2, .12)
    with fine():
        box(0, -.35, 2.3, 3.0, .08, .7, frame)
        box(0, -.29, 2.3, 2.8, .03, .56, screen)
        box(1.1, 0, 1.22, .7, .6, .16, metal)
        box(1.1, 0, 1.33, .6, .5, .05, frame)
        box(-1.0, 0, 1.15, .5, .36, .04, canvas, 15)
        for i in range(3):
            lathe(-.2+.22*i, .1, [(.07, 1.13), (.07, 1.3), (.03, 1.33)], (amber, metal, spore)[i], 7)
    box(3.2, .3, .08, 1.8, 1.8, .16, rust)
    solid(3.2, .3, .02, 1.8, 1.8, .24)
    bar((3.2, -.7, 0), (3.2, -.7, 1.5), .05, frame, 5)
    box(3.2, -.68, 1.5, .5, .12, .4, screen)
    spot('work.0', 0, -1.1, 0, 0)


@piece('Fuel stand: two pumps under a leaf, with a tank of plant oil', 5000)
def fuelstand():
    isle = round_rect(0, 0, 9.6, 2.6, 1.2, 1)
    skirt(isle, [(0, -.6), (0, .2)], stone)
    cap(isle, .2, pave)
    lay(isle, -.6, .2)
    sk.tube([(-3.4, 0, .1), (-3.3, 0, 3), (-2.4, 0, 5), (0, 0, 5.9)], .2, shell, 9, smooth=True)
    solid(-3.35, 0, 1.8, .5, .5, 3.6)
    for k in sides:
        pts = [Vector((-3.2, k*.2, 4.0)), Vector((-1.6, k*1.4, 5.5)), Vector((1.2, k*2.0, 5.75)), Vector((4.4, k*1.5, 5.3)), Vector((6.2, k*.7, 5.9))]
        blade(pts, (0, 1, 0), [.8, 3.0, 3.9, 2.8, .4], thick=.2, droop=.12, hard=False)
    solid(.8, 0, 5.6, 8.5, 6.6, .3)
    for x in (-.6, 2.4):
        s = Set(x, 0, .2, 0)
        s.box(0, 0, .85, .85, .7, 1.7, jade, .08)
        s.box(0, 0, 1.75, .95, .8, .14, shell, .04)
        s.solid(0, 0, 0, 1.8, .9, .75)
        with fine():
            for o in sides:
                s.box(0, o*.36, 1.3, .55, .03, .36, screen)
                pts = [(x+.4, o*.3, 1.4), (x+.75, o*.5, .7), (x+.8, o*.5, .5), (x+.5, o*.45, 1.2)]
                sk.tube([Vector(p) for p in pts], .035, frame, 5)
    # The tank lies behind on two saddles.
    for x in (-2.2, 2.2):
        block(x, -4.4, -.5, 1.1, .7, 2.6, stone, bevel=.06)
    sk.tube([(-4, -4.4, 1.9), (4, -4.4, 1.9)], 1.35, shell, 16, smooth=True)
    for x in (-4, 4):
        sk.tube([(x*.99, -4.4, 1.9), (x*1.1, -4.4, 1.9)], .95, shell, 14)
        sk.tube([(x*.9, -4.4, 1.9), (x*.95, -4.4, 1.9)], 1.4, jade, 16)
    solid(0, -4.4, 1.5, 8.6, 2.2, 3.4)
    pipe([(3, -3.4, .8), (3, -1.6, .3), (2.4, -.8, .1)], .09, metal, 6)
    letters('OIL', 0, -3.02, 2.0, .9, 0, jade)
    spot('work.0', .9, 1.0, .2, 180)


dry = fk.paint('Autumn sprigs', 'e8c47c', .9, tex='sprigs', span=1, card=True)


@piece('Yard, 16 m: worn slabs with moss in the joints, and mud where trucks turn', 1500)
def yard(): yard_(16, 16)


def yard_(w, d):
    n, m = w//2, d//2
    for i in range(n):
        for j in range(m):
            x, y = -w/2+2*i+1, -d/2+2*j+1
            edge = i in (0, n-1) or j in (0, m-1)
            if edge and rng.random() < .3:
                continue
            q = .98
            z = .05+rng.uniform(-.008, .008)
            face([(x+a*q, y+b*q, z) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], rng.choice((pave, pave, stone, slate, mud)), (0, 0, 1))
            if edge:
                for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    if abs(x+a*q) > w/2-.1 or abs(y+b*q) > d/2-.1:
                        face([(x+a*q-b*q, y+b*q-a*q, -.3), (x+a*q+b*q, y+b*q+a*q, -.3), (x+a*q+b*q, y+b*q+a*q, z), (x+a*q-b*q, y+b*q-a*q, z)], stone, (a, b, 0))
    cap(rect(0, 0, w-2, d-2), .02, soil)
    solid(0, 0, -.2, w, d, .5)
    for _ in range(w*d//16):
        x, y = rng.randrange(1, n)*2-w/2, rng.uniform(-d/2+.4, d/2-.4)
        if rng.random() < .5:
            x, y = rng.uniform(-w/2+.4, w/2-.4), rng.randrange(1, m)*2-d/2
        plant(x, y, .03, rng.uniform(.1, .2), 'fern' if rng.random() < .3 else 'reed', 2, rng.uniform(.12, .3))


@piece('Yard, 16 by 8 m', 900)
def yard_half(): yard_(16, 8)


@piece('Reed bed at a shore, 11 by 6 m', 1500)
def reedbed():
    root()
    for i in range(46):
        a, q = i*2.39996, math.sqrt((i+.5)/46)
        x, y = 5.5*q*math.cos(a)+rng.uniform(-.4, .4), 3*q*math.sin(a)+rng.uniform(-.4, .4)
        plant(x, y, -.25, rng.uniform(.5, .8), 'reed', 3, rng.uniform(1.6, 2.7)*(1.1-.35*q), dry if rng.random() < .68 else sprig)
    for i in range(9):
        a = rng.uniform(0, math.tau)
        plant(5*math.cos(a), 2.7*math.sin(a), -.1, .5, 'fern', 2, .8)


@piece('Undergrowth, 9 by 7 m: ferns, shrubs, lupins and a mossy stone', 1500)
def thicket():
    root()
    for i in range(34):
        a, q = i*2.39996, math.sqrt((i+.5)/34)
        x, y = 4.5*q*math.cos(a), 3.5*q*math.sin(a)
        k = rng.random()
        if k < .3:
            tuft(x, y, -.05, rng.uniform(.6, 1.15)*(1.15-.4*q))
        elif k < .75:
            plant(x, y, -.05, rng.uniform(.4, .7), 'fern', 3)
        elif k < .9:
            plant(x, y, -.05, rng.uniform(.35, .5), 'lupin', 2, rng.uniform(.8, 1.2))
        else:
            plant(x, y, -.05, .5, 'reed', 2, 1.3, dry)
    for x, y, r in ((1.6, .8, .8), (-2.2, -1.2, .55)):
        s = [(r*(1+.25*math.sin(i*2.1))*math.cos(math.tau*i/7), r*(1+.2*math.cos(i*3))*math.sin(math.tau*i/7)) for i in range(7)]
        loft([[(x+a*k, y+b*k, z) for a, b in s] for k, z in ((1.1, -.3), (1, .3*r), (.62, .8*r), (.06, .95*r))], [rock, rock, green])
        solid(x, y, .2*r, 1.5*r, 1.5*r, 1.1*r)


# ---- Seed --------------------------------------------------------------------------------------------

def drum_house(x, y, door_turn, r=5., gaps=()):
    """A round guard house of two floors and a roof one can stand on, 8 m high. gaps: openings in its parapet."""
    body = round_(x, y, r, 24, math.pi/24)
    d = way(door_turn)
    gate_ = Opening(x+d[0]*r, y+d[1]*r, 1.9, FLOOR, 2.7)
    base(body)
    floor(body, FLOOR, 1.4, slate)
    slots = [Opening(x+r*math.sin(math.radians(a)), y+r*math.cos(math.radians(a)), 1.5, z+1.1, z+2.1, 'open')
             for a, z in ((door_turn+90, 0), (door_turn+180, 0), (door_turn+45, 4), (door_turn+135, 4), (door_turn+225, 4), (door_turn+315, 4))]
    wall(body, FLOOR, 8, .35, shell, plaster, [gate_]+slots, glass, frame)
    with fine():
        box(x+d[0]*(r+.5), y+d[1]*(r+.5), 2.95, 2.4, 1.3, .2, jade, door_turn, bevel=.05)
        box(x+d[0]*(r+.4), y+d[1]*(r+.4), 2.83, 1.2, .16, .05, warm, door_turn)
    s = Set(x, y, 0, door_turn)
    run = RUN
    a, b = s.at(-2.0, -run/2), s.at(2.0, run/2)
    hole, _ = flight(a.x, a.y, FLOOR, 4, door_turn, c=stone, rails='r')
    hole2, _ = flight(b.x, b.y, 4, 8, door_turn+180, c=stone, rails='r')
    floor(grow(body, -.05), 4, .3, deck, ceil, holes=[hole], turn=door_turn)
    floor(grow(body, -.05), 8, .3, pave, ceil, holes=[hole2], turn=door_turn+180)
    well(hole2, 8, door_turn+180)
    lip(body, 4, .3)
    lip(body, 8, 1.1)
    parapet(body, 8, gaps=gaps)
    lamps(body, 3.66, 1.4, 4)
    lamps(body, 7.66, 1.4, 4)
    entry(body, gate_, FLOOR)


@piece('Reed ring: a jade ring over the road between two guard houses, with a walk above the trucks', 30000)
def ringgate():
    ring_r, cz = 12.2, 5.6
    hoop(0, .9, cz, ring_r, 1.5, 2.0, jade, shell, -40, 220, 56)
    for a in range(-36, 220, 16):                     # joints and bolts
        t = math.radians(a)
        with fine():
            box((ring_r+.02)*math.cos(t), .9, cz+(ring_r+.02)*math.sin(t), 1.62, 2.1, .22, frame, roll=-a)
    for k in sides:
        t = math.radians(-22 if k > 0 else 202)
        x = ring_r*math.cos(t)
        fk.tier(x, .9, -1.6, 2.6, 4.4, 5.0, 2.6, 3.0, stone)
        box(x, .9, 2.68, 2.8, 3.2, .2, shell, bevel=.05)
    # Strips of light on its inside, that one drives through.
    for a in range(4, 180, 11):
        t0, t1 = math.radians(a), math.radians(a+6)
        q = ring_r-.77
        with fine():
            face([(q*math.cos(t), y, cz+q*math.sin(t)) for t, y in ((t0, .75), (t1, .75), (t1, 1.05), (t0, 1.05))], warm, (-math.cos(t0), 0, -math.sin(t0)))
    for k in sides:
        drum_house(k*17, -3, 0, gaps=[Opening(k*12, -3, 1.9, 8, 9.1)])
    # The walk hangs behind the ring.
    floor(rect(0, -3, 24.6, 2.1), 8, .3, deck, metal, shell)
    for k in sides:
        rail([(-12.1, -3+k*1.0), (12.1, -3+k*1.0)], 8, ochre)
        box(0, -3+k*1.02, 7.75, 24.4, .12, .5, jade)
        for x in (-7.5, 0, 7.5):
            top = cz+math.sqrt(ring_r**2-x*x)-.7
            with fine():
                bar((x, -3+k*1.0, 7.9), (x, .4, top), .05, metal, 5)
    for x in (-4.6, 3.8):                             # shields half way
        box(x, -2.1, 8.62, 2.0, .12, 1.24, shell, bevel=.04)
        solid(x, -2.1, 8.62, 2, .14, 1.24)
    for k in sides:
        with mark('banner'):
            for o in sides:
                rows = [[(k*(9.2+.75*j)+.05*math.sin(j+3*v), 2.05+.02*o+.06*math.sin(2*j+4*v), 11.6-4.2*v-.12*j) for j in range(3)] for v in (0, .33, .66, 1)]
                loft(rows, jade, closed=False, flip=(o > 0) == (k > 0))
        bar((k*8.9, 2.05, 11.7), (k*11, 2.05, 11.4), .05, metal, 5)
        spot('post.%d' % (k > 0), k*17.6, .6, 8, 0)
    spot('post.2', 1, -3, 8, 0)
    spot('post.3', 17, -5.8, 4, 180)
    spot('roof', -17, -5.6, 8, 180)


@piece('Seed vault: a round glasshouse of lit seed shelves under white petals, with a balcony over the water', 30000)
def seedvault():
    r, n = 12, 40
    body = round_(0, 0, r, n, math.pi/n)
    base(body)
    floor(body, FLOOR, 1.5, slate)
    doors = [Opening(0, r, 2.6, FLOOR, 2.8), Opening(0, -r, 2.6, FLOOR, 2.8), Opening(*polar(0, 0, r, 200)[:2], 1.7, 4, 6.6), Opening(*polar(0, 0, r, -20)[:2], 1.7, 4, 6.6)]
    panes = []
    for i in range(15):
        a = 90+24*i+12
        x, y, _ = polar(0, 0, r, a)
        panes += [Opening(x, y, 3.5, .9, 3.4, 'glass')]
        if min(abs((a-q+180) % 360-180) for q in (200, -20)) > 14:
            panes += [Opening(x, y, 3.5, 4.7, 7.4, 'glass')]
    wall(body, FLOOR, 8, .4, shell, plaster, doors+panes, glass, frame, pitch=1.2)
    lip(body, 4, .3)
    lip(body, 8, .8, .9)
    # Petals from the eaves to the crown, glass between them.
    prof = [(12.4, 8.2), (11.4, 10.4), (8.6, 12.4), (5.2, 13.5), (3.1, 13.9)]
    spin(0, 0, [(q*.985, z-.22) for q, z in prof], glass, 40)
    for i in range(10):
        a = math.radians(36*i+18)
        d = Vector((math.cos(a), math.sin(a), 0))
        s = Vector((d.y, -d.x, 0))
        pts = [d*q+Vector((0, 0, z)) for q, z in [(13.5, 6.6)]+prof]
        blade(pts, s, [.7, 2.2, 3.3, 2.9, 1.9, 1.1], thick=.26, droop=.1, hard=False)
        with fine():
            b = a+math.radians(18)
            for (q0, z0), (q1, z1) in zip(prof, prof[1:]):
                bar((q0*math.cos(b), q0*math.sin(b), z0), (q1*math.cos(b), q1*math.sin(b), z1), .07, frame, 4)
    spin(0, 0, [(3.4, 13.6), (3.4, 14.3), (3.0, 14.5), (2.9, 14.1)], jade, 24)
    spin(0, 0, [(3.0, 14.3), (2.3, 15.1), (1.2, 15.6), (.05, 15.7)], glass, 20)
    for (q0, z0), (q1, z1) in zip(prof, prof[1:]):
        for i in range(12):
            a = math.radians(30*i)
            d = Vector((math.cos(a), math.sin(a), 0))
            beam(d*q0+Vector((0, 0, z0)), d*q1+Vector((0, 0, z1)), (q0+q1)*math.tan(math.pi/12), .3)
    fk.disc_solid(0, 0, 3.3, 13.8, 15, 8)
    # The gallery round the well, stairs in the well, the column of jars in its middle.
    oct_ = round_(0, 0, 6.8, 20, 0)
    ring = grow(body, -.35)
    cap(ring, 4, deck, True, [oct_])
    cap(ring, 3.7, ceil, False, [oct_])
    loft([[(x, y, 4) for x, y in oct_], [(x, y, 3.7) for x, y in oct_]], metal, smooth=False)
    for i in range(20):
        x, y, t = polar(0, 0, 9.35, 18*i+9)
        solid(x, y, 3.85, 3.75, 4.9, .3, t)
    foot = (5.2, -4.2)
    head = stairs(*foot, FLOOR, 4, 0, metal, 1.6, ochre, 'lr')
    floor(rect(5.75, head[1]+.75, 2.7, 1.6), 4.004, .3, deck, ceil, metal)
    line = [p for p in round_(0, 0, 6.9, 40, 0)]
    a0 = [i for i, p in enumerate(line) if not (p[0] > 4.6 and head[1]-.1 < p[1] < head[1]+1.6)]
    k = next(i for i in range(40) if i in a0 and (i-1) % 40 not in a0)
    path = [line[(k+j) % 40] for j in range(len(a0))]
    rail(path, 4, ochre, every=3)
    rail([(4.4, head[1]+.0), (4.4, head[1]+1.55), (5.4, head[1]+1.55)], 4, ochre)
    sk.tube([(0, 0, 0), (0, 0, 8.4)], .34, metal, 10, smooth=True)
    for i, z in enumerate((.35, 2.0, 3.65, 5.3, 6.9)):
        lathe(0, 0, [(.5, z-.1), (1.9, z), (1.9, z+.1), (.5, z+.14)], shell, 20)
        for j in range(9):
            a = math.tau*(j+.5*(i % 2))/9
            jar(1.45*math.cos(a), 1.45*math.sin(a), z+.12, 1.25, .27, amber, 7)
    fk.disc_solid(0, 0, 1.95, FLOOR, 8, 8)
    # Shelves on both floors, some against the glass so that they shine out.
    def shelf(a, q, z, w, h):
        x, y, t = polar(0, 0, q, a)
        s = Set(x, y, z, t)
        with fine():
            for j in (-1, 0, 1):
                s.box(j*(w/2-.04), 0, h/2, .07, .5, h, frame)
            for j in range(4):
                s.box(0, 0, .2+j*(h-.3)/3.2, w, .5, .05, wood)
                s.box(0, .02, .2+j*(h-.3)/3.2+.22, w-.2, .3, .34, amber)
                for m in range(4):
                    s.box((m-1.5)*w*.235+.06*math.sin(3*m+j), .02, .2+j*(h-.3)/3.2+.24, .1+.05*(m % 2), .34, .4, (frame, wood)[(m+j) % 2])
        s.solid(0, 0, 0, h, w, .6)
    for i in range(15):
        a = 90+24*i+12
        d0 = min(abs((a-q+180) % 360-180) for q in (90, 270))
        if d0 > 14:
            shelf(a, 11.0, FLOOR, 3.1, 2.7)
        if min(abs((a-q+180) % 360-180) for q in (200, -20)) > 14 and i % 3:
            shelf(a, 11.0, 4, 3.1, 2.5)
    for x, y, t in ((-6.2, 3.4, 60), (-6.2, -3.6, 120), (3.4, 7.4, 20), (-2.6, -7.6, 190)):
        counter(x, y, FLOOR, 2.8, t)
    for x, y, t in ((-7.8, 5, 130), (2.5, -8.3, 180)):
        counter(x, y, 4, 2.6, t, .7)
    lamps(body, 3.66, 3, 4.5)
    # The balcony over the south half, one storey up, with stairs at both ends.
    tray = crescent(0, 0, 12.1, 14.7, 180, 360, False, False)
    cap(tray, 4, deck)
    cap(tray, 3.7, shade, False)
    skirt(tray, [(0, 3.7), (.12, 3.72), (.12, 4.1), (0, 4.12)], shell)
    for i in range(12):
        x, y, t = polar(0, 0, 13.35, 187.5+15*i)
        solid(x, y, 3.85, 3.9, 2.7, .3, t)
        if i % 2:
            bx, by, _ = polar(0, 0, 14.2, 187.5+15*i)
            bar((bx*.86, by*.86, 1.8), (bx, by, 3.7), .1, jade, 6)
    rail([polar(0, 0, 14.6, 180+9*i)[:2] for i in range(21)], 4, ochre, every=3)
    for k in sides:
        stairs(k*13.4, RUN, FLOOR-.06, 4, 180, metal, 1.7, ochre, 'lr')
    for i, (x, y, t, z) in enumerate(((-5.0, 2.7, 240, FLOOR), (-5.0, -2.9, 300, FLOOR), (2.9, 6.1, 20, FLOOR), (-6.8, 4.2, 310, 4), (0, -13.4, 180, 4))):
        spot('work.%d' % i, x, y, z, t)
    spot('capture', -3.6, .2, FLOOR, 90)
    spot('door', 0, 13.4, 0, 0)
    spot('door', 0, -13.4, 0, 180)
    spot('post.0', 9, -10.2, 4, 140)
    plaque(0, 12.35, 6.1, .36)
    for k in sides:
        bed_(k*4.6, 13.6, 0, 4.4, 1.3, 0, ('reed', 'fern')[k > 0], .7)


@piece('Relay tower: a round deck on four splayed legs, dishes and masts, with stairs up the middle', 16000)
def relay():
    top = 9.
    for x in sides:
        for y in sides:
            a = [Vector((x*6.3, y*6.3, -1.2)), Vector((x*5.5, y*5.5, 1.4)), Vector((x*4.6, y*4.6, top-1.6)), Vector((x*5.2, y*5.2, top-.3))]
            sk.tube(a, .42, shell, 9, smooth=True)
            for p, q in zip(a, a[1:]):
                beam(p, q, .75, .75)
            fk.tier(x*6.2, y*6.2, -1.6, .8, 2.6, 2.6, 1.6, 1.6, stone)
            with fine():
                lathe(x*5.05, y*5.05, [(.6, 4.0), (.62, 4.5), (.55, 4.52)], jade, 9)
    for z in (4.4,):
        q = 5.0
        for a, b in (((-q, -q), (q, -q)), ((q, -q), (q, q)), ((q, q), (-q, q)), ((-q, q), (-q, -q))):
            if a[1] == -q and b[1] == -q:
                pass
            bar((*a, z+.4), (*b, z+.4), .16, frame, 6)
    head, t = climb(0, 0, 0, 3, metal, 7.6)
    body = round_(0, 0, 7.4, 28, 0)
    d = Vector(way(t))
    r_ = Vector(way(t+90))
    run = 3/math.tan(math.radians(SLOPE))
    hx, hy = r_*3.0+d*run*.117
    hole = (hx, hy, 1.95, run*.77)
    floor(body, top, .4, deck, shade, holes=[hole], turn=t)
    well(hole, top, t)
    skirt(body, [(-1.6, top-1.3), (-.2, top-.5), (.3, top-.35), (.35, top+.1), (.1, top+.25), (-.02, top)], [shade, shell, shell, jade, shell])
    rail([*body, body[0]], top, ochre, every=2.6)
    # Sheets of armour on the railing, with gaps to look through.
    for i in range(0, 28, 4):
        x, y, tt = polar(0, 0, 7.32, 360*(i+1)/28)
        box(x, y, top+.72, 3.0, .1, 1.3, shell, tt, bevel=.04)
        solid(x, y, top+.72, 3, .14, 1.36, tt)
    # The cabin of the watch, a little off the middle, and what listens on its roof.
    cx, cy = 2.5, 1.8
    cab = round_(cx, cy, 2.7, 16, 0)
    e = Opening(cx, cy-2.7, 1.5, top, top+2.6)
    wall(cab, top, top+3.1, .25, shell, plaster, [e]+ribbon(cab, top+1.1, top+2.5, [e], 'glass'), glass, frame, pitch=1.2)
    cap(cab, top+2.95, ceil, False)
    spin(cx, cy, [(2.7, top+2.8), (3.2, top+3.0), (3.2, top+3.25), (2.3, top+3.7), (.05, top+3.9)], jade, 16)
    lay(cab, top+3, top+3.7)
    console(cx-.6, cy+1.5, top, 160, 1.7)
    dish(cx+.2, cy, top+3.7, 1.9, 60, 30)
    dish(-3.2, 4.4, top, 1.5, 300, 35)
    solid(-3.2, 4.4, top+.9, .5, .5, 1.8)
    for x, y, h in ((cx-1.4, cy+.8, 9), (-1.0, -6.2, 11), (6.3, -1.6, 7)):
        bar((x, y, top), (x, y, top+h), .07, metal, 5)
        with fine():
            for i in range(5):
                box(x, y, top+h*(.45+.12*i), 1.2-.18*i, .05, .05, metal, 90*(i % 2)+15)
            box(x, y, top+h, .16, .16, .16, fire)
    cases(2.6, -4.4, top, 20, 1.1, 1.1)
    spot('work.0', cx-.3, cy+.4, top, 340)
    spot('post.0', 5.2, -3.2, top, 120)
    spot('post.1', -5.6, 1.6, top, 270)


@piece('Store: a white half barrel with a truck bay, racks and a loft', 9000)
def store():
    w, y0, y1 = 13., -8., 7.5
    floor(rect(0, (y0+y1)/2, w, y1-y0), FLOOR, 1.4, slate, None, stone)
    r = w/2
    side_ = [Opening(r, 3.8, 1.8, FLOOR, 2.7), Opening(r, -4, 3, 1.1, 2.4, 'open')]
    wall([(r, y0), (r, y1)], FLOOR, 3.4, .4, shell, plaster, side_, glass, frame, closed=False)
    wall([(-r, y1), (-r, y0)], FLOOR, 3.4, .4, shell, plaster, [Opening(-r, 0, 5, 1.6, 2.9, 'glass')], glass, frame, closed=False)
    barrel(0, y0-.4, y1+1.6, r+.35, 3.2, shell, .72, 14, thick=.36, inner=ceil)
    for y in (y0+2.5, -.5, y1-2.5):
        arch(0, y, r+.45, 3.2, .3, .7, jade, .72, 14)
    arch(0, y1+1.2, r+.42, 3.2, .6, .8, jade, .72, 14, 3.2)
    arch(0, y0-.2, r+.42, 3.2, .5, .6, jade, .72, 14, 3.2)
    # The front: the bay to the left of the middle, a door to the right; the back: a door.
    wall([(r, y1), (-r, y1)], FLOOR, 5.3, .35, stone, plaster, [Opening(-1.8, y1, 5.8, FLOOR, 4.9), Opening(4.3, y1, 1.7, FLOOR, 2.7)], glass, frame, closed=False)
    wall([(-r, y0), (r, y0)], FLOOR, 5.3, .35, stone, plaster, [Opening(-4, y0, 1.7, FLOOR, 2.7), Opening(3.2, y0, 3, 5.1-.9, 5.2, 'open')], glass, frame, closed=False)
    for y, o in ((y1-.1, 1), (y0+.1, -1)):
        pts = [(q*math.cos(math.radians(t)), y, 3.2+(r+.1)*.72*math.sin(math.radians(t))) for t in range(0, 181, 12) for q in (r+.1,) if (r+.1)*.72*math.sin(math.radians(t)) > 2.05]
        pts = [(pts[0][0], y, 5.3)]+pts+[(pts[-1][0], y, 5.3)]
        face(pts, glass, (0, o, 0))
        solid(0, y, 6.4, 9, .2, 2.2)
    loft_ = rect(0, -5.4, w-.7, 4.6)
    floor(loft_, 4, .3, deck, ceil, metal)
    rail([(-6.2, -3.1), (2.9, -3.1)], 4, ochre)
    stairs(4.0, -3.1+RUN, FLOOR, 4, 180, metal, 1.6, ochre, 'r')
    for x in (-3, 1.5):
        solid(x, -3.2, 1.95, .2, .2, 3.7)
        box(x, -3.2, 1.95, .2, .2, 3.7, frame)
    rack(-5.6, 3.6, FLOOR, 4.2, 90, 2.4, .9, crop=False)
    rack(-1.6, -7.2, FLOOR, 3, 0, 2.4, .9, crop=False)
    rack(1.8, -5.1, FLOOR, 3, 90, 2.4, .9, crop=False)
    cases(5.0, -6.4, FLOOR, 8, high=1.7)
    cases(-4.2, -2.2, FLOOR, 8, 1.5, 2.2, jade)
    cases(-5.0, -4.6, FLOOR, 3, 1.6, 2.2)
    cases(-3.2, -4.5, FLOOR, -4, 1.5, 2.2, jade)
    cases(-5.4, -.6, FLOOR, 5, high=1.1)
    cases(-4.4, -6.4, 4, 5, high=1.1)
    cases(-2.8, -6.2, 4, 15, high=1.6)
    counter(1, -6.8, 4, 2.6, 0)
    with fine():
        for y in (-5, 0, 5):
            box(0, y, 7.5, 5, .2, .08, strip)
    fk.point('bay', -1.8, 2.2, FLOOR, 0)
    for i, (x, y) in enumerate(((-4.2, 6), (2.2, .6), (-4, 1.4), (2.2, 5.4))):
        spot('stock.%d' % i, x, y, FLOOR, 0)
    spot('work.0', -4.4, 3.6, FLOOR, 270)
    spot('work.1', 1, -5.8, 4, 180)
    spot('post.0', 3.2, -6.4, 4, 180)
    spot('door', r+1.3, 3.8, 0, 90)
    spot('door', 4.3, y1+1.9, 0, 0)
    spot('door', -4, y0-1.3, 0, 180)


@piece('Control house: a banded white drum-ended house of two floors with a map table and a roof terrace', 14000)
def control():
    body = round_rect(0, 0, 23, 15, 6, 1.8)
    base(body)
    doors = [Opening(3, 7.5, 2.0, FLOOR, 2.8), Opening(-4, -7.5, 1.8, FLOOR, 2.7), Opening(11.5, 0, 1.7, FLOOR, 2.7)]
    floor(body, FLOOR, 1.4, slate)
    storey(body, FLOOR, 4-FLOOR, doors, 1.05, 2.9)
    more = [Opening(-6, 7.5, 3.2, 5.05, 6.6, 'open'), Opening(6.5, -7.5, 3.2, 5.05, 6.6, 'open'), Opening(-11.5, 0, 3, 5.05, 6.6, 'open'), Opening(11.5, 0, 3, 5.05, 6.6, 'open')]
    storey(body, 4, 3.7, more, 1.0, 2.9)
    hole, _ = flight(-7.6, -2.2, FLOOR, 4, 0, c=stone)
    hole2, _ = flight(6.6, 3.0, 4, 7.7, 180, c=stone)
    floor(grow(body, -.05), 4, .35, slate, ceil, holes=[hole])
    floor(grow(body, -.05), 7.7, .35, pave, ceil, holes=[hole2])
    well(hole, 4, 0)
    well(hole2, 7.7, 180)
    lip(body, 4, .3)
    lip(body, 7.7, 1.1)
    parapet(body, 7.7)
    lamps(body, 3.62, 2.6, 4.5)
    lamps(body, 7.32, 2.6, 4.5)
    for x, y in ((-3, 7.5), (-8, 7.5), (1, -7.5), (8, 7.4)):
        rib(body, nearest(body, x, y), 1.0, .4, 8.95)
    # The round table with the land on it.
    lathe(1.4, -.6, [(.8, FLOOR), (.6, .6), (1.9, .9), (1.9, 1.02)], shell, 16)
    lathe(1.4, -.6, [(1.75, 1.02), (1.2, 1.06), (.6, 1.16), (.02, 1.1)], screen, 16)
    fk.disc_solid(1.4, -.6, 1.8, FLOOR, 1.05, 8)
    for x, y, z, t, w in ((6.8, -5.9, FLOOR, 180, 3), (9.6, 3.6, FLOOR, 60, 2.2), (-2.4, 5.6, FLOOR, 0, 2.4), (-2, -5.8, 4, 180, 3), (1, 5.9, 4, 0, 3), (9.4, -3, 4, 110, 2)):
        console(x, y, z, t+180, w)
    rack(-10, 1.5, FLOOR, 3, 90, 2.2, .7, crop=False)
    rack(-3.6, -1.2, FLOOR, 3.2, 90, 2.2, .7, crop=False)
    rack(1.6, .4, 4, 4, 0, 2.2, .7, crop=False)
    counter(-4.4, 2.8, 4, 2.8, 90)
    counter(8.6, 4.8, 4, 2.4, 130)
    vent(-3.4, 1.6, 7.7, 0, 2.6, 1.6, 1.2)
    vent(1.8, -3.6, 7.7, 90, 2, 1.4, 1.9)
    dish(-7.4, -2.6, 7.7, 1.7, 250)
    solid(-7.4, -2.6, 8.4, .5, .5, 1.6)
    mast(9.2, 2.0, 7.7, 6)
    rooftop(body, 7.7, 1.1, r=.6)
    spot('capture', -.9, 1.4, FLOOR, 180)
    spot('work.0', 6.8, -4.6, FLOOR, 180)
    spot('work.1', -2.4, 4.3, FLOOR, 0)
    spot('work.2', -2, -4.5, 4, 180)
    spot('post.0', -5.4, 5.8, 4, 0)
    spot('post.1', 3.0, 5.2, 7.7, 0)
    spot('roof', 0, 0, 7.7, 0)
    for o in doors:
        entry(body, o, FLOOR, 1.2)
    plaque(5.6, 7.52, 5.75, .3)


@piece('Petals: five white ribs that fan out over a parking yard, glass between them', 9000)
def petals():
    peaks = [7.6, 9.4, 11, 9.8, 8.0]
    lines = []
    for i, h in enumerate(peaks):
        x = -8.8+4.4*i
        a = (i-2)*.09                                    # they fan out
        d = Vector((math.sin(a), math.cos(a), 0))
        s = Vector((d.y, -d.x, 0))
        o = Vector((x*.8, -7.6, 0))
        prof = [(-.4, -.8), (-.2, 1.6), (.8, h*.55), (3.4, h*.86), (7, h*.98), (11, h*.93), (14.4, h*.86), (16.6, h*.92)]
        pts = [o+d*q+Vector((0, 0, z)) for q, z in prof]
        blade(pts, s, [1.5, 1.7, 2.7, 3.6, 3.9, 3.4, 2.1, .4], thick=.4, droop=.16)
        lines.append((pts, s))
        fk.tier(o.x-d.x*.2, o.y-.25, -1.2, 1.0, 2.6, 2.4, 2.0, 1.6, stone)
        with fine():
            m = pts[4]-Vector((0, 0, .7))
            box(m.x, m.y, m.z, .24, 2.6, .1, strip, math.degrees(a))
    for (p, s), (q, t) in zip(lines, lines[1:]):
        for up in (1, -1):
            loft([[p[j]+s*[0, 0, 1.0, 1.4, 1.5, 1.2][j]-Vector((0, 0, .55)), q[j]-t*[0, 0, 1.0, 1.4, 1.5, 1.2][j]-Vector((0, 0, .55))] for j in range(2, 6)], glass, closed=False, flip=up < 0)
        with fine():
            for j in range(2, 6):
                k = [0, 0, 1.0, 1.4, 1.5, 1.2][j]
                bar(tuple(p[j]+s*k-Vector((0, 0, .5))), tuple(q[j]-t*k-Vector((0, 0, .5))), .06, frame, 4)
    # Between the feet: things for a crew, and planting up the ribs.
    for i in range(4):
        x = (-6.6+4.4*i)*.8
        if i in (0, 3):
            bed_(x, -7.8, 0, 2.2, 1.2, 0, 'fern', .7)
        for k in range(3):
            tuft(x+rng.uniform(-1, 1), -8.8, 0, .6)
    for i in (1, 3):
        ivy(-8.8*.8+4.4*.8*i, -6.9, .8, 1.5)


# ---- Spore -------------------------------------------------------------------------------------------

@piece('Arch crane: a jade arch of 39 m with a trolley and a pallet of cultures on its hook', 14000)
def archcrane():
    half, high, n = 17.6, 13.4, 24
    def p(t, dr=0):
        return Vector(((half+dr)*math.cos(t), 0, 1.2+(high+dr)*math.sin(t)))
    ang = [math.pi*i/n for i in range(n+1)]
    for s, w in ((-1, .5), (1, .5)):                    # two flanges and a web between
        pass
    def sect(t):
        k = 1+.55*abs(math.cos(t))**2                   # it is thicker at the feet
        o, i = p(t, .85*k), p(t, -.85*k)
        return o, i, .85+.25*abs(math.cos(t))
    rows = [sect(t) for t in ang]
    for o_, flip in ((0, True), (1, False)):
        loft([[r[o_]+Vector((0, y*r[2], 0)) for r in rows] for y in (-1, 1)], jade, closed=False, flip=flip, over=True)
    for y, flip in ((-1, True), (1, False)):
        loft([[r[k]+Vector((0, y*r[2], 0)) for r in rows] for k in (1, 0)], jade, closed=False, smooth=False, flip=flip)
    for a, b in zip(ang[::2], ang[2::2]):
        u, v = p(a), p(b)
        d = v-u
        solid(*((u+v)/2), d.length+.1, 1.9, 1.9, 0, 0, -math.degrees(math.atan2(d.z, d.x)))
    with fine():
        for i in range(1, n):                           # plates and lights along it
            t = ang[i]
            o, q, w = sect(t)
            m = (o+q)/2
            if i % 2:
                box(m.x, 0, m.z, .16, 2*w+.1, (o-q).length+.1, frame, roll=90-math.degrees(t))
            for y in sides:
                box(m.x, y*(w+.03), m.z, .5, .08, .5, metal if i % 6 else ochre, roll=45, bevel=.05)
            if i % 3 == 0:
                box(q.x, 0, q.z-.06, .8, .5, .1, warm, roll=90-math.degrees(t))
    for k in sides:
        fk.tier(k*17.9, 0, -1.6, 2.8, 5.4, 5.6, 3.6, 3.4, stone)
        box(k*17.9, 0, 2.9, 3.9, 3.7, .24, shell, bevel=.06)
        box(k*17.9, 2.4, 1.0, 1.2, .5, 1.6, rust, bevel=.05)
        with fine():
            for i in range(4):
                box(k*17.9, 2.66, .55+.32*i, .9, .04, .07, frame)
    # The rail under it, the trolley, the hook.
    z = 11.3
    bar((-9.5, 0, z), (9.5, 0, z), .22, ochre, 6)
    solid(0, 0, z, 19, .4, .5)
    for x in (-9, -4.5, 0, 4.5, 9):
        t = math.acos(x/half)
        top = 1.2+high*math.sin(t)-1
        bar((x, 0, z), (x, 0, top), .09, frame, 5)
    x = 3.2
    box(x, 0, z-.1, 2.6, 1.9, 1.0, rust, bevel=.1)
    box(x, 0, z-.75, 1.8, 1.4, .4, frame, bevel=.05)
    solid(x, 0, z-.3, 2.6, 1.9, 1.3)
    with fine():
        for k in sides:
            sk.tube([(x+k*.8, -.95, z+.1), (x+k*.8, .95, z+.1)], .42, frame, 10)
            for y in (-.4, .4):
                bar((x+k*.6, y, z-.9), (x+k*.9, y*1.3, 6.9), .025, frame, 4)
        box(x, .97, z-.1, 1.4, .04, .5, warm)
    box(x, 0, 6.85, 2.3, 1.3, .16, ochre)
    for k in sides:
        for y in sides:
            bar((x+k*1.05, y*.55, 6.8), (x+k*1.05, y*.55, 4.7), .035, metal, 4)
    box(x, 0, 4.62, 2.4, 1.4, .16, wood)
    for i in range(3):
        for y in sides:
            jar(x-.75+.75*i, y*.34, 4.7, 1.7, .3, spore, 8, True)
    solid(x, 0, 5.7, 2.4, 1.4, 2.4)
    # The cabin on one foot, from where it is driven.
    cab = round_rect(-12.6, 2.6, 3.2, 2.6, .8, .8)
    base(cab, 0, 1.2, .3)
    floor(cab, FLOOR, 1, slate)
    o = Opening(-11.0, 2.6, 1.5, FLOOR, 2.7)
    wall(cab, FLOOR, 3, .2, shell, plaster, [o]+ribbon(cab, 1.1, 2.4, [o], 'open'), glass, frame)
    lip(cab, 3, .3, .4)
    cap(grow(cab, -.02), 3.02, moss)
    cap(cab, 2.85, ceil, False)
    lay(cab, 2.85, 3.3)
    console(-13.1, 3.2, FLOOR, 180, 1.6)
    spot('work.0', -12.4, 2.2, FLOOR, 0)


@piece('Rack for a pallet of cultures: the frame, that stays when the stock is gone', 1600)
def spore_rack():
    w, d, h = 3.2, 1.6, 2.2
    box(0, 0, .09, w, d, .18, wood)
    for x in (-w/2+.05, 0, w/2-.05):
        for y in sides:
            box(x, y*(d/2-.05), h/2, .09, .09, h, jade)
    for z in (.62, 1.5, h-.04):
        for y in sides:
            box(0, y*(d/2-.05), z, w, .07, .08, rust if z == .62 else jade)
        for x in (-w/2+.05, 0, w/2-.05):
            box(x, 0, z, .07, d, .08, jade)
    with fine():
        box(0, d/2+.0, 1.06, .8, .03, .5, shell)
        for i in range(3):
            box(0, d/2+.02, .92+.13*i, .6, .02, .05, frame)
    solid(0, 0, h/2, w, d, h)


@piece('The load of a rack: eight glass cylinders of spores', 3000)
def spore_load():
    for i in range(4):
        for y in sides:
            jar(-1.18+.79*i+.0, y*.38, .18, 1.85, .34, spore, 8, True)
    solid(0, 0, 1.1, 3.0, 1.4, 1.8)


@piece('Freight hall: three truck bays under three shells, a gallery behind them and a way in over the roof', 14000)
def freight():
    w, y0, y1 = 36., -9., 8.
    floor(rect(0, (y0+y1)/2, w, y1-y0), FLOOR, 1.5, slate, None, stone)
    bays = [Opening(x, y1, 6.2, FLOOR, 5.0) for x in (-12, 0, 12)]
    wall([(18, y1), (-18, y1)], FLOOR, 6.6, .45, shell, plaster, bays, glass, frame, closed=False)
    back = [Opening(-9, y0, 1.8, FLOOR, 2.7), Opening(9, y0, 1.8, 4, 6.5), Opening(1.5, y0, 5, 1.1, 2.5, 'open'), Opening(-14, y0, 4, 1.1, 2.9, 'glass'), Opening(0, y0, 9, 4.9, 6.2, 'glass')]
    wall([(-18, y0), (18, y0)], FLOOR, 6.6, .45, shell, plaster, back, glass, frame, closed=False)
    wall([(18, y0+.4), (18, y1-.4)], FLOOR, 6.6, .45, shell, plaster, [Opening(18, 4.6, 1.8, FLOOR, 2.7), Opening(18, -2, 4, 5, 6.2, 'open')], glass, frame, closed=False)
    wall([(-18, y1-.4), (-18, y0+.4)], FLOOR, 6.6, .45, shell, plaster, [Opening(-18, -5.4, 1.8, FLOOR, 2.7), Opening(-18, 2, 4, 1.1, 2.9, 'glass')], glass, frame, closed=False)
    for i, x in enumerate((-12, 0, 12)):
        top = 6.4
        barrel(x, y0-.6, y1+2.2+(.8 if i == 1 else 0), 6.05, top, shell, .56 if i != 1 else .74, 12, thick=.4, inner=ceil)
        q = .56 if i != 1 else .74
        arch(x, y1+1.8+(.8 if i == 1 else 0), 6.0, top, .7, .9, jade, q, 12)
        arch(x, y0-.4, 6.0, top, .6, .6, jade, q, 12)
        for y, o in ((y1-.1, 1), (y0+.1, -1)):
            fan(x, y, 5.9, top, glass, q, 12, o)
            solid(x, y, top+1.6, 9, .2, 2.6)
        with fine():
            for k in sides:
                box(x+k*2.2, 1, top+2.2 if i != 1 else top+3.2, .24, 9, .1, strip)
            moon(x, y1+.26, 5.75, .3, 0, jade)
            for k in sides:
                box(x+k*3.5, y1+.3, 1, .5, .3, 2, ochre)
        for k in sides:
            block(x+k*3.6, y1+.7, -.3, .95, .45, .8, rust, bevel=.06)
    for x in (-18, -6, 6, 18):                           # what carries the shells in front
        fk.tier(x, y1+1.5, -1.4, 6.5, 1.5, 1.8, .9, 1.4, shell)
    for x in (-6, 6):                                   # half walls between the bays
        wall([(x, y1-.3), (x, .6)], FLOOR, 3.2, .3, plaster, jade, closed=False)
        solid(x, y0+4.2, 5.2, .4, .4, 2.6)
        box(x, y0+4.2, 5.3, .4, .4, 2.6, frame)
    # The gallery along the back, a stair inside, and a stair outside up to its own door.
    gal = rect(0, y0+2.2, 35.2, 4)
    floor(gal, 4, .3, deck, ceil, metal)
    rail([(-17.6, y0+4.2), (14.7, y0+4.2)], 4, ochre)
    stairs(15.8, y0+4.2+RUN, FLOOR, 4, 180, metal, 1.6, ochre, 'r')
    for x in (-15, -9, -3, 3, 9):
        box(x, y0+4.1, 1.9, .2, .2, 3.7, frame)
        solid(x, y0+4.1, 1.9, .2, .2, 3.7)
    floor(rect(9, y0-1.2, 3.2, 1.9), 4, .3, deck, metal, metal)
    rail([(10.6, y0-.3), (10.6, y0-2.1), (7.4, y0-2.1)], 4, ochre)
    stairs(7.4-RUN, y0-1.25, 0, 4, 90, metal, 1.6, ochre, 'lr')
    for x in (7.8, 10.3):
        bar((x, y0-1.9, -.4), (x, y0-1.9, 3.8), .1, frame, 6)
        solid(x, y0-1.9, 1.8, .2, .2, 4)
    # Stock, benches, a hoist.
    for x, y, t in ((-13.5, -5.6, 0), (-4.4, -5.6, 0), (4.6, -5.8, 0)):
        rack(x, y, FLOOR, 3.6, t, 2.5, .9, crop=False)
    for x, y, h in ((-16.5, 5.6, 1.9), (-16.4, 3.9, 1.1), (4.6, 5.8, 1.1), (7.5, 5.8, 1.9), (7.4, 2.2, 1.1), (-7.4, 5.6, 1.6), (11.8, -6.2, 1.9), (13.4, -6.4, 1.1)):
        cases(x, y, FLOOR, rng.uniform(-8, 8), high=h)
    counter(-1.2, -8.1, 4, 3.4, 0, .8)
    console(-12, -7.9, 4, 0, 2.4)
    rack(4.4, -8.2, 4, 3.4, 0, 2.2, .7, crop=False)
    for i, x in enumerate((-12, 0, 12)):
        spot('bay' if i == 0 else 'bay', x, 2.6, FLOOR, 0)
    for i, (x, y) in enumerate(((-15.4, 1.0), (-8, 2.5), (-3.9, 5.9), (3.9, 2.4), (15.6, 6.0), (8.2, -.4))):
        spot('stock.%d' % i, x, y, FLOOR, 0)
    spot('capture', 0, -3.6, FLOOR, 0)
    spot('work.0', -12, -6.8, 4, 180)
    spot('work.1', -1.2, -7.1, 4, 180)
    spot('work.2', -13.4, -4.5, FLOOR, 180)
    spot('work.3', 9.8, -5.2, FLOOR, 100)
    spot('post.0', 9.0, y0-1.1, 4, 180)
    spot('post.1', 12, y0+3.4, 4, 0)
    spot('door', -9, y0-1.4, 0, 180)
    spot('door', 19.4, 4.6, 0, 90)
    spot('door', -19.4, -5.4, 0, 270)


@piece('Culture lab: a glazed drum of cylinders on a narrower foot, with a stair to its roof', 14000)
def culturelab():
    r0, r1 = 9.6, 12.4
    foot, drum = round_(0, 0, r0, 32, 0), round_(0, 0, r1, 40, 0)
    base(foot)
    floor(foot, FLOOR, 1.5, slate)
    doors = [Opening(0, r0, 2.2, FLOOR, 2.8), Opening(*polar(0, 0, r0, 200)[:2], 1.7, FLOOR, 2.7), Opening(*polar(0, 0, r0, 320)[:2], 1.7, FLOOR, 2.7)]
    storey(foot, FLOOR, 4-FLOOR, doors, 1.1, 2.8)
    # The cove under the upper floor, with its lights.
    spin(0, 0, [(r0-.02, 2.95), (r0+.5, 3.2), (r1-.4, 3.62), (r1, 3.95)], shell, 40)
    with fine():
        for i in range(16):
            x, y, t = polar(0, 0, r1-1.4, 22.5*i)
            box(x, y, 3.36, 1.1, .2, .06, warm, t, tilt=-12)
    windows = [Opening(*polar(0, 0, r1, 36*i+18)[:2], 6.4, 5.0, 7.7, 'glass') for i in range(10) if i not in (2, 7)]
    windows += [Opening(*polar(0, 0, r1, 36*i+18)[:2], 4.4, 5.1, 6.7, 'open') for i in (2, 7)]
    wall(drum, 4, 8.2, .35, shell, plaster, windows, glass, frame, pitch=1.6)
    lip(drum, 4, .3)
    lip(drum, 8.2, 1.1)
    for a in (0, 72, 144, 216, 288):
        rib(drum, nearest(drum, *polar(0, 0, r1, a)[:2]), 1.0, 3.8, 9.4)
    hole, _ = flight(-5.0, -3.4, FLOOR, 4, 0, c=stone)
    hole2, _ = flight(6.6, 3.2, 4, 8.2, 180, c=stone)
    core = (0, 0, 4.2, 4.2)
    floor(grow(drum, -.05), 4, .35, slate, ceil, holes=[hole, core])
    floor(grow(drum, -.05), 8.2, .35, moss, ceil, holes=[hole2])
    well(hole, 4, 0)
    well(hole2, 8.2, 180)
    parapet(drum, 8.2)
    rail([(-2.1, -2.1), (2.1, -2.1), (2.1, 2.1), (-2.1, 2.1), (-2.1, -2.1)], 4, ochre)
    # A culture two floors high in the middle, and a lantern of glass over it.
    lathe(0, 0, [(1.7, FLOOR), (1.7, .8), (1.5, .9)], jade, 16)
    spin(0, 0, [(1.4, .85), (1.4, 7.3)], glass, 18)
    lathe(0, 0, [(1.55, 7.2), (1.55, 7.6), (.8, 7.8)], metal, 16)
    fk.disc_solid(0, 0, 1.6, FLOOR, 7.8, 8)
    for i in range(9):
        a, z = i*2.4, 1.3+.62*i
        lathe(.45*math.cos(a), .45*math.sin(a), [(.05, z-.5), (.5-.02*i, z), (.05, z+.6)], spore, 8)
    spin(0, 0, [(3.0, 8.2), (3.0, 8.9), (2.7, 9.0)], shell, 20)
    spin(0, 0, [(2.8, 8.9), (2.2, 10.0), (1.2, 10.6), (.05, 10.8)], glass, 20)
    with fine():
        for i in range(10):
            a = math.tau*i/10
            bar((2.8*math.cos(a), 2.8*math.sin(a), 8.95), (1.2*math.cos(a), 1.2*math.sin(a), 10.6), .05, frame, 4)
    fk.disc_solid(0, 0, 2.9, 8.2, 10.2, 8)
    # Benches and cylinders.
    for a, q, z, t in ((60, 6.6, FLOOR, 0), (120, 6.4, FLOOR, 0), (250, 6.8, FLOOR, 0), (355, 6.4, FLOOR, 0), (85, 9.2, 4, 0), (135, 9.4, 4, 0), (265, 9.2, 4, 0), (320, 9.2, 4, 0)):
        x, y, look = polar(0, 0, q, a)
        counter(x, y, z, 3.0, look+t)
    for a in (20, 160, 195, 225, 295, 345, 60, 110):
        for j in (-6, 0, 6):
            x, y, _ = polar(0, 0, 10.9, a+j)
            jar(x, y, 4, 2.0, .42, spore, 9)
        x, y, t = polar(0, 0, 10.9, a)
        solid(x, y, 5, 3.0, .9, 2)
    lamps(drum, 7.82, 2.2, 4.5)
    lamps(foot, 3.62, 2.4, 4.5)
    rooftop(drum, 8.2, 1.2, r=.7)
    vent(-5, 4, 8.2, 30, 2.4, 1.6, 1.3)
    vent(-3.4, -6.4, 8.2, 80, 2, 1.5, 1.8)
    spot('roof', 0, 6, 8.2, 0)
    spot('post.0', -8.6, -5.4, 8.2, 240)
    for i, (a, q, z) in enumerate(((60, 5.5, FLOOR), (250, 5.7, FLOOR), (85, 8.1, 4), (265, 8.1, 4))):
        x, y, t = polar(0, 0, q, a)
        spot('work.%d' % i, x, y, z, t)
    for o in doors:
        entry(foot, o, FLOOR, 1.4)


@piece('Dispatch house: an office of glass on a white foot, with a balcony all round and three petals for a roof', 12000)
def dispatch():
    low, up = round_rect(0, 0, 17, 10.4, 4, 1.4), round_rect(-.6, 0, 11.4, 6.6, 2.4, 1.2)
    base(low)
    floor(low, FLOOR, 1.4, slate)
    doors = [Opening(1, 5.2, 2.4, FLOOR, 2.8), Opening(-2.5, -5.2, 1.7, FLOOR, 2.7), Opening(-8.5, 0, 1.7, FLOOR, 2.7)]
    storey(low, FLOOR, 4-FLOOR, doors, 1.1, 2.7)
    floor(grow(low, -.05), 4, .35, pave, ceil)
    lip(low, 4, 1.1)
    gap = Opening(8.5, 0, 1.9, 4, 5.1)
    parapet(low, 4, gaps=[gap])
    lamps(low, 3.62, 2.2, 4)
    e = [Opening(5.1, 0, 1.6, 4, 6.6), Opening(-3, -3.3, 1.6, 4, 6.6)]
    wall(up, 4, 7.3, .28, shell, plaster, e+ribbon(up, 4.9, 6.9, e, 'glass'), glass, frame, pitch=1.3)
    cap(up, 7.2, ceil, False)
    lay(up, 7.2, 7.6)
    lip(up, 7.3, .2, .5)
    for k, h in ((-1, 9.2), (0, 10.4), (1, 9.4)):
        o = Vector((-.6+k*3.7, 0, 0))
        blade([o+Vector((0, y, z)) for y, z in ((5.4, 6.6), (4.2, 8.0), (1.4, h-.5), (-1.6, h), (-4.6, h-.7), (-7.4, h-1.6+.5*abs(k)), (-8.6, h-1.2))], (-1, 0, 0), [.6, 2.4, 3.7, 3.9, 3.2, 1.5, .3], thick=.24, droop=.13)
        for y in (3.4, -4.4):
            bar((o.x, y, 5.1 if abs(y) > 3.5 else 7.3), (o.x, y, 8.3), .09, frame, 5)
    # The stair outside, along the short end: the way to the balcony without the house.
    floor(rect(9.6, 0, 2.4, 2.4), 4, .3, deck, metal, metal)
    rail([(10.75, 1.15), (10.75, -1.15), (8.7, -1.15)], 4, ochre)
    stairs(9.75, 1.2+RUN, 0, 4, 180, metal, 1.7, ochre, 'lr')
    solid(10.6, -1, 1.9, .2, .2, 3.6)
    bar((10.6, -1, -.4), (10.6, -1, 3.8), .1, frame, 6)
    # Inside: the counter of the drivers, lockers, and the desk of the watch above.
    counter(1.2, .6, FLOOR, 4.4, 0)
    rack(-5.6, 2.6, FLOOR, 3, 90, 2.2, .7, crop=False)
    rack(-1.4, -1.6, FLOOR, 2.8, 90, 2.2, .7, crop=False)
    s = Set(5.8, -2.6, FLOOR, 30)
    s.box(0, 0, .42, 2.4, .8, .1, wood)
    s.box(0, 0, .2, .3, .5, .4, frame)
    s.solid(0, 0, 0, .5, 2.4, .8)
    console(-1.6, 2.2, 4, 180, 3.0)
    console(-4.6, 1.4, 4, 130, 1.6)
    mast(-6.4, 0, 4, 9)
    solid(-6.4, 0, 5, .3, .3, 2)
    dish(6.5, -3.0, 4, 1.1, 60)
    solid(6.5, -3, 4.6, .4, .4, 1.2)
    with fine():
        box(4.9, 5.3, 2.0, 2.4, .1, 1.3, frame)
        box(4.9, 5.37, 2.0, 2.2, .02, 1.1, screen)
        for i in range(3):
            box(-5+1.1*i, 5.5, .45, .9, .5, .9, (jade, shell, rust)[i], bevel=.05)
    solid(-3.9, 5.5, .45, 3.2, .5, .9)
    spot('work.0', 1.2, -.7, FLOOR, 0)
    spot('work.1', -1.4, .9, 4, 0)
    spot('post.0', 2.6, 4.3, 4, 0)
    spot('post.1', -5.6, -3.4, 4, 220)
    for o in doors:
        entry(low, o, FLOOR, 1.2)
    plaque(-3.4, 5.22, 4.4, .24)


@piece('A stand of firs, 11 m across, with ferns under them', 6000)
def firs():
    root()
    for x, y, h, r, n in ((-2.6, 1.4, 21, 4.2, 14), (2.8, 2.6, 16, 3.3, 12), (.8, -3.0, 18, 3.6, 13), (4.6, -1.8, 9, 2.4, 9), (-4.4, -3, 7, 2.2, 8)):
        k = len(fk._solids)
        v = len(sk.bm.verts)
        fir(h, r, n, bare=.12 if h > 10 else .05)
        sk.bm.verts.ensure_lookup_table()
        for i in range(v, len(sk.bm.verts)):
            sk.bm.verts[i].co += Vector((x, y, 0))
        for s in fk._solids[k:]:
            s['center'][0] -= x
            s['center'][2] += y
    for i in range(14):
        a, q = i*2.39996, 5.2*math.sqrt((i+.5)/14)
        plant(q*math.cos(a), q*math.sin(a), -.05, rng.uniform(.4, .7), 'fern' if i % 4 else 'bough', 2)


# ---- High Weir ---------------------------------------------------------------------------------------

CREST = 7.1


def dam(x0, x1, foot=-2., rails=True, back=0.):
    """The body of the weir between x0 and x1: a battered face to the front, a walk on its crest."""
    l, m = x1-x0, (x0+x1)/2
    prof = [(5.4+(-foot)*.32, foot), (4.6, 0), (2.4, 5.2), (1.7, 6.2), (1.7, CREST+1.05), (1.35, CREST+1.05), (1.35, CREST), (-1.9, CREST), (-1.9, back-2)]
    for (a, z0), (b, z1), c in zip(prof, prof[1:], (mud, stone, stone, shell, shell, shell, pave, stone)):
        face([(x0, a, z0), (x1, a, z0), (x1, b, z1), (x0, b, z1)], c, (0, z1-z0, a-b), uv=[(x0, z0+a*.4), (x1, z0+a*.4), (x1, z1+b*.4), (x0, z1+b*.4)])
    for x, o in ((x0, -1), (x1, 1)):
        face([(x, a, z) for a, z in prof], stone, (o, 0, 0))
    n = 5
    for i in range(n):                                    # its solid in steps along the batter
        a, b = foot+(6.2-foot)*i/n, foot+(6.2-foot)*(i+1)/n
        z = (a+b)/2
        y = 4.6-z*.42 if z > 0 else 4.6-z*.32
        solid(m, (y-1.9)/2, z, l, y+1.9, b-a)
    solid(m, -.1, 6.65, l, 3.6, .9)
    solid(m, 1.52, CREST+.5, l, .36, 1.1)
    box(m, 1.52, CREST+1.1, l, .5, .12, jade)
    if rails:
        rail([(x0+.12, -1.8), (x1-.12, -1.8)], CREST, ochre)


@piece('Weir, 16 m of its wall: battered concrete with a walk on the crest, stained and overgrown', 2600)
def weir_wall():
    dam(-8, 8)
    for x in (-8, 0):
        fk.tier(x+.7, 3.4, -2, 5.6, 1.4, 5.6, 1.2, 1.6, stone, dy=-1.6)
        box(x+.7, 1.9, 6.0, 1.5, 1.7, .5, shell, bevel=.05)
    with fine():
        for x in (-3.4, 4.4):                             # drains with what they leave on the wall
            bar((x, 3.2, 4.4), (x, 3.9, 4.35), .16, metal, 8)
            face([(x-.3, 3.05, 4.2), (x+.3, 3.05, 4.2), (x+.45, 4.72, .1), (x-.5, 4.72, .1)], mud, (0, 1, .4))
        for x in (-4, 4):
            box(x, 1.8, 6.75, 1.0, .1, .16, warm)
    for i in range(12):
        x = -7.4+14.8*i/11+rng.uniform(-.4, .4)
        tuft(x, 5.3+rng.uniform(-.2, .6), 0, rng.uniform(.5, .95))
        if rng.random() < .4:
            ivy(x, 4.5, .3, 1.8, 0, .42)


@piece('Weir, 16 m with the stairs up to its crest', 3200)
def weir_steps():
    dam(-8, 8)
    run = 3.6/math.tan(math.radians(SLOPE))
    # Two flights along the face on a white ramp wall, a landing half way.
    stairs(-7.3, 5.9, -.05, 3.55, 90, stone, 1.8, ochre, 'r', True)
    x = -7.3+run
    block(x+1.0, 5.9, -1.5, 3.55, 2.0, 1.9, stone)
    block(x+1.0, 4.2, -1.5, 3.55, 2.0, 1.7, stone)
    rail([(x+.0, 6.8), (x+1.95, 6.8), (x+1.95, 3.3)], 3.55, ochre)
    stairs(x+.05, 4.1, 3.55, CREST, 270, stone, 1.7, ochre, 'r', True)
    e = x+.05-run
    block(e-.8, 3.3, 3, CREST, 1.7, 3.4, stone)
    rail([(e-1.6, 1.8), (e-1.6, 5.0), (e, 5.0)], CREST, ochre)
    # The parapet opens at the head of the stairs.
    keep = []
    for s in fk._solids:
        c, h = s['center'], s['half']
        if abs(c[1]-CREST-.5) < .02 and abs(h[1]-.55) < .02 and h[0] > 7:
            lo, hi = -(e-.0), -(e-1.6)                    # X is mirrored in the game
            keep += [dict(s, center=[round((-8+lo)/2, 3), c[1], c[2]], half=[round((lo+8)/2, 3), h[1], h[2]]), dict(s, center=[round((8+hi)/2, 3), c[1], c[2]], half=[round((8-hi)/2, 3), h[1], h[2]])]
        else:
            keep.append(s)
    fk._solids[:] = [s for s in keep if s['half'][0] > .03]
    cut = [f for f in sk.bm.faces if all(v.co.z > CREST-.01 and v.co.y > 1.2 and v.co.y < 1.9 for v in f.verts) and abs(f.calc_center_median().x) < .5]
    ps = {}
    for f in cut:
        ps[f] = [tuple(v.co) for v in f.verts], list(sk.materials)[f.material_index], tuple(f.normal)
    import bmesh as _b
    _b.ops.delete(sk.bm, geom=cut, context='FACES')
    for pts, c, n in ps.values():
        for a, b in ((-8, e-1.6), (e, 8)):
            face([(a if p[0] < 0 else b, p[1], p[2]) for p in pts], c, n)
    for i in range(6):
        tuft(1+1.3*i, 5.2, 0, rng.uniform(.5, .9))
    with fine():
        box(x+1.9, 6.0, 4.9, .1, .3, .3, warm)


@piece('Weir: three gates between four hoist towers, 48 m, with the water that falls between them', 30000)
def weir():
    foot = -13.
    piers = (-19.5, -6.5, 6.5, 19.5)
    for x in piers:
        # A pier like a ship's bow against the water, a tower on it.
        plan = [(x-1.6, 7.4), (x-1.6, -4.4), (x, -6.4), (x+1.6, -4.4), (x+1.6, 7.4)]
        fk.prism(plan[::-1], foot, CREST, stone)
        solid(x, .8, (foot+CREST)/2, 3.2, 13, CREST-foot)
        fk.tier(x, 6.6, foot, 2, 3.2, 8, 3.2, 1.8, stone, dy=-2.6)
        tw = round_rect(x, 1.6, 5.0, 6.2, 1.3, 1.1)
        gaps = [Opening(x+k*2.5, .8, 2.4, CREST+1.1, CREST+2.4, 'open') for k in sides]+[Opening(x, -1.5, 1.6, CREST, CREST+2.6)]
        wall(tw, CREST, 13.6, .4, shell, plaster, gaps+[Opening(x, 4.7, 1.6, CREST+1.1, CREST+2.2, 'open'), Opening(x, 4.7, 1.8, 11.2, 12.6, 'glass')], glass, frame)
        lip(tw, 10.4, .2, .4)
        cap(tw, 10.2, ceil, False)
        lay(tw, 10.2, 10.6)
        spin(x, 1.6, [(3.5, 13.5), (3.7, 13.9), (3.5, 14.2), (2.2, 15.4), (.05, 15.9)], jade, 16)
        solid(x, 1.6, 14.2, 5, 5.6, 1.4)
        rib(tw, nearest(tw, x, 4.7), 1.1, CREST-2, 14)
        cap(tw, CREST+.02, slate)
        with fine():
            box(x, .6, 10.1, 1.6, .24, .06, strip)
    for x in (-13, 0, 13):
        # The sill, the glide the water takes, the raised gate, and the hoist's beam above.
        a, b = x-4.9, x+4.9
        prof = [(-4.2, foot), (-4.2, 4.2), (-2.2, 4.7), (.6, 4.7), (2.8, 3.6), (4.2, 1.0), (5.0, -3), (6.0, foot)]
        loft([[(q, y, z) for y, z in prof] for q in (a, b)], stone, closed=False, flip=True)
        for y0, y1, z0, z1 in ((-4.2, 2.4, foot, 4.6), (2.4, 4.4, foot, .8), (4.4, 5.6, foot, -4)):
            solid(x, (y0+y1)/2, (z0+z1)/2, 9.8, y1-y0, z1-z0)
        fall = [(-6, 5.9), (-1, 5.85), (1.2, 5.5), (3.4, 4.3), (4.9, 1.8), (5.9, -2), (6.9, -8.2)]
        cuts = [0, .13, .15, .3, .44, .46, .6, .73, .755, .9, 1]
        for i, (q0, q1) in enumerate(zip(cuts, cuts[1:])):  # broad ropes of white, dark water between some of them
            d, thin = .2*math.sin(i*2.3+x), i in ((1, 7), (4, 7), (1, 4))[int(x/13)+1]
            pts = []
            for k, u in enumerate((a+(b-a)*q0, a+(b-a)*q1)):
                in_ = [0]*7
                pts.append([(u+(1-2*k)*-.12*s_, y+((d if j > 2 else 0)*j*.4 if not thin else -.12), z) for j, ((y, z), s_) in enumerate(zip(fall, in_))])
            loft(pts, water if thin else foam, closed=False, flip=True)
        loft([[(u, y-.55, z-.1) for y, z in fall] for u in (a, b)], water, closed=False, flip=True)
        with fine():
            for i in range(9):
                u = a+.5+(b-a-1)*i/8
                lathe(u, 7.6+.5*math.sin(i*2), [(1.3, -8.2), (1.0, -7.2+.5*math.sin(i)), (.3, -6.4+.5*math.sin(i))], foam, 7)
        for i in range(6):                                # a round gate leaf, lifted clear of the water
            t0, t1 = [math.radians(12+44*q/6) for q in (i, i+1)]
            p = [(2.6-5.2*math.cos(t)+1.6, 6.0+5.2*math.sin(t)-1.0) for t in (t0, t1)]
            for y_, f_ in ((0, True), (.16, False)):
                loft([[(q, p[0][0]+y_, p[0][1]), (q, p[1][0]+y_, p[1][1])] for q in (a+.15, b-.15)], steel, closed=False, flip=f_)
        solid(x, -.6, 8.6, 9.5, .5, 3)
        box(x, 1.2, 13.0, 9.0, 1.3, .8, rust, bevel=.06)
        solid(x, 1.2, 13, 9, 1.3, .8)
        with fine():
            for k in sides:
                lathe(x+k*2.6, 1.2, [(.6, 12.2), (.6, 12.5)], frame, 10)
                for y in (-.3,):
                    bar((x+k*2.6, 1.0, 12.4), (x+k*2.6, .2, 9.4), .05, metal, 4)
        # The walk goes over on the side of the lake.
        floor(rect(x, -2.9, 10.2, 2.4), CREST, .35, deck, metal, shell)
        rail([(a-.1, -4.0), (b+.1, -4.0)], CREST, ochre)
        rail([(a-.1, -1.8), (b+.1, -1.8)], CREST, ochre)
    for x in piers:                                       # round each tower on the lake's side
        floor(rect(x, -3.0, 3.6, 2.6), CREST+.004, .35, pave, None, shell)
        rail([(x-1.8, -4.25), (x+1.8, -4.25)], CREST, ochre)
    for k in sides:
        dam(*sorted((k*21.1, k*24)), foot=foot)
        floor(rect(k*22.6, -2.3, 3.2, 2.0), CREST+.002, .35, pave, None, stone)


@piece('Penstocks: two pipes of 36 m on trestles, high enough for a truck to pass under', 3000)
def penstock():
    for x in (-1.5, 1.5):
        pts = [Vector((x, 18, 6.4)), Vector((x, -15.5, 6.2)), Vector((x, -18, 5.6))]
        sk.tube(pts, 1.05, shell, 14, smooth=True)
        for y in (17.4, 9, 0, -9, -15.4):
            sk.tube([(x, y-.18, 6.2+.2*(y+15)/33), (x, y+.18, 6.2+.2*(y+15)/33)], 1.25, jade if y in (0, 17.4) else metal, 14)
        solid(x, 0, 6.3, 2.0, 36, 2.0)
    for y in (-15, 1.5, 12):
        for k in sides:
            fk.tier(k*2.3, y, -1, .7, 1.5, 1.5, 1.1, 1.1, stone)
            bar((k*2.3, y, .6), (k*1.5, y, 5.2), .2, frame, 7)
            beam((k*2.3, y, .6), (k*1.5, y, 5.2), .4, .4)
        box(0, y, 5.1, 4.6, .5, .4, frame)
        solid(0, y, 5.1, 4.6, .5, .4)
        with fine():
            bar((-2.1, y, 1.6), (1.6, y, 4.8), .06, metal, 4)
            bar((2.1, y, 1.6), (-1.6, y, 4.8), .06, metal, 4)


@piece('Turbine hall: seven white petals over three machines, with a gallery, a crane and glass ends', 30000)
def turbines():
    w, d = 34., 50.
    X, Y = w/2, d/2
    floor(rect(0, 0, w, d), FLOOR, 1.7, slate, None, stone)
    east = [Opening(X, -6, 1.9, FLOOR, 2.7), Opening(X, -17, 5, 1.1, 2.9, 'glass'), Opening(X, 6, 5, 1.1, 2.6, 'open'), Opening(X, 18, 5, 1.1, 2.9, 'glass')]
    west = [Opening(-X, 3.6, 1.9, FLOOR, 2.7), Opening(-X, -10, 1.9, 4, 6.4), Opening(-X, 18, 5, 4.9, 6.1, 'open'), Opening(-X, 1, 5, 4.9, 6.1, 'glass'), Opening(-X, -18, 5, 1.1, 2.8, 'glass')]
    wall([(X, -Y), (X, Y)], FLOOR, 6.5, .5, shell, plaster, east, glass, frame, closed=False)
    wall([(-X, Y), (-X, -Y)], FLOOR, 6.5, .5, shell, plaster, west, glass, frame, closed=False)
    wall([(X, Y), (-X, Y)], FLOOR, 6.5, .5, stone, plaster, [Opening(9, Y, 6.2, FLOOR, 5.0), Opening(-3, Y, 1.9, FLOOR, 2.7), Opening(-10, Y, 7, 1.1, 5.4, 'glass')], glass, frame, closed=False)
    wall([(-X, -Y), (X, -Y)], FLOOR, 6.5, .5, stone, plaster, [Opening(4, -Y, 1.9, FLOOR, 2.7), Opening(-8, -Y, 9, 1.4, 5.4, 'glass')], glass, frame, closed=False)
    peaks = [10.2, 12.2, 14.4, 16.6, 14.8, 12.6, 10.6]
    curve = lambda h: [(-19.6, 1.0), (-18.4, 5.0), (-14.5, h*.78), (-7, h*.96), (1.5, h), (10, h*.9), (16.4, 6.6+(h-10)*.3), (21, 5.6+(h-10)*.25), (23, 6.3+(h-10)*.3)]
    rows = []
    for i, h in enumerate(peaks):
        y = -21.6+7.2*i
        pts = [Vector((x, y, z)) for x, z in curve(h)]
        wide = [1.4, 2.6, 4.6, 5.6, 5.8, 5.4, 4.2, 2.0, .3]
        blade(pts, (0, 1, 0), wide, thick=.42, droop=.12)
        fk.tier(-19.5, y, -1.6, 1.4, 2.6, 2.8, 1.8, 2.0, stone)
        rows.append((pts, wide))
        with fine():
            m = pts[4]
            box(m.x-3, y, m.z-1.0, 5, .24, .1, strip)
    # Glass between the petals, on frames; and the ends.
    ribs = [[(p+Vector((0, k*w_*.42, -.5))) for p, w_ in zip(pts, wide)][1:7] for pts, wide in rows for k in (-1, 1)]
    for a, b in zip(ribs[1::2], ribs[2::2]):
        for up in (0, 1):
            loft([[p-Vector((0, 0, .02*up)) for p in a], [p-Vector((0, 0, .02*up)) for p in b]], glass, closed=False, flip=bool(up))
        with fine():
            for p, q in zip(a[1:], b[1:]):
                bar(tuple(p), tuple(q), .08, frame, 4)
    for s, h, o in ((-1, peaks[0], -1), (1, peaks[-1], 1)):
        y = s*(Y-.12)
        prof = [(x, z-.35) for x, z in curve(h)[1:7]]
        prof = [(-X, 6.5)]+[(x, z) for x, z in prof if z > 6.6 and -X < x < X]+[(X, 6.5)]
        for up in (o,):
            face([(x, y, z) for x, z in prof], glass, (0, up, 0))
        solid(-1, y, 8, 26, .2, 2.6)
        with fine():
            for x in (-11, -5.5, 0, 5.5, 11):
                box(x, y, 6.5+1.5, .16, .24, 3.0, frame)
    # Three machines: a drum with its ring of steps, a cap, a shaft housing; penstocks come in from +X.
    for i, y in enumerate((10.4, -3.0, -16.4)):
        x = 5.5
        lathe(x, y, [(4.3, FLOOR), (4.3, .5)], stone, 28)
        lathe(x, y, [(3.4, .5), (3.4, 3.3), (3.0, 3.7), (1.4, 3.9), (1.4, 4.7), (.9, 5.0), (.02, 5.1)], jade, 28)
        spin(x, y, [(3.43, 1.5), (3.5, 1.5), (3.5, 1.9), (3.43, 1.9)], metal, 28)
        spin(x, y, [(3.44, 2.9), (3.44, 3.1)], warm, 28)
        fk.disc_solid(x, y, 4.3, FLOOR, .5, 8)
        fk.disc_solid(x, y, 3.4, .5, 3.8, 8)
        fk.disc_solid(x, y, 1.4, 3.8, 5, 6)
        with fk.moving('turn', 'z', x, y, 0, 210-25*i), fine():   # the shaft's collar, inside the cap's own solid
            lathe(x, y, [(.62, 5.1), (.62, 5.2), (.4, 5.26), (.4, 5.5), (.3, 5.56), (.02, 5.56)], metal, 14)
            for j in range(4):
                a = math.tau*j/4
                box(x+.5*math.cos(a), y+.5*math.sin(a), 5.26, .34, .12, .12, ochre, -math.degrees(a))
        with fine():
            for j in range(10):
                a = math.tau*j/10
                box(x+3.45*math.cos(a), y+3.45*math.sin(a), 2.2, .24, .3, 3.2, frame, -math.degrees(a)+90)
            for j in range(8):
                a = math.tau*j/8+.2
                lathe(x+2.3*math.cos(a), y+2.3*math.sin(a), [(.12, 3.75), (.12, 3.95)], ochre, 6)
        pipe([(X, y, 5.2), (13.2, y, 5.2), (11.6, y, 3.2), (11.6, y, 1.4), (8.6, y, 1.2)], .85, shell, 12)
        solid(13.6, y, 5.2, 6.6, 1.7, 1.7)
        solid(11.4, y, 2.0, 1.9, 1.7, 4)
    # The gallery along -X, its stairs, the bridge between the machines, the control desk.
    run = RUN
    floor(rect(-14.6, -2, 4.4, 45.4), 4, .3, deck, ceil, metal)
    rail([(-12.4, 20.6), (-12.4, 5.2)], 4, ochre)
    rail([(-12.4, 3.2), (-12.4, -24.6)], 4, ochre)
    stairs(-12.4+run, 4.2, FLOOR, 4, 270, metal, 1.7, ochre, 'lr')
    for y in range(-22, 21, 6):
        solid(-12.6, y, 2, .26, .26, 3.8)
        box(-12.6, y, 2, .26, .26, 3.8, frame)
    # The way in over the outside: a stair at the gallery's own door.
    floor(rect(-X-3.4, -10, 6.4, 2.3), 4, .3, deck, metal, metal)
    rail([(-X-.3, -8.9), (-X-6.6, -8.9), (-X-6.6, -11.1)], 4, ochre)
    stairs(-X-5.4, -11.1-run, 0, 4, 0, metal, 1.7, ochre, 'lr')
    rail([(-X-4.4, -11.1), (-X-.3, -11.1)], 4, ochre)
    for x, y in ((-X-6.2, -9.2), (-X-3.6, -10.9)):
        solid(x, y, 1.8, .22, .22, 4)
        bar((x, y, -.4), (x, y, 3.8), .11, frame, 6)
    # A crane on rails, high up.
    for x in (-10.8, 14.6):
        box(x, 0, 7.0, .4, d-1.4, .5, ochre)
        solid(x, 0, 7, .4, d-1.4, .5)
    box(1.9, 6.4, 7.6, 25.6, 1.0, .8, rust, bevel=.06)
    solid(1.9, 6.4, 7.6, 25.6, 1, .8)
    with fine():
        box(4.5, 6.4, 6.9, 1.6, 1.6, .7, frame, bevel=.05)
        bar((4.5, 6.4, 6.6), (4.5, 6.4, 5.6), .05, metal, 4)
    # A rotor taken out for repair, benches, stock.
    lathe(-6.6, -12.4, [(1.6, FLOOR), (1.6, .3), (.5, .5), (.5, 2.4), (.3, 2.6)], metal, 14)
    fk.disc_solid(-6.6, -12.4, 1.6, FLOOR, .4, 6)
    solid(-6.6, -12.4, 1.4, .9, .9, 2.4)
    with fine():
        for j in range(10):
            a = math.tau*j/10
            box(-6.6+.95*math.cos(a), -12.4+.95*math.sin(a), 1.3, .9, .08, 1.3, (metal, rust)[j % 3 == 0], -math.degrees(a), 22)
    counter(-6.8, -18.6, FLOOR, 4.2, 0)
    counter(-10.9, -13.2, FLOOR, 3.4, 90)
    console(-4.6, 1.2, FLOOR, 270, 3.2)
    console(-15.4, 1, 4, 270, 3.0)
    rack(-14.8, 14, 4, 3.6, 90, 2.2, .8, crop=False)
    rack(-15.6, -18, FLOOR, 4, 90, 2.4, .9, crop=False)
    rack(-15.6, 13.2, FLOOR, 4, 90, 2.4, .9, crop=False)
    for x, y, h in ((-9.4, 22.8, 1.9), (-11, 22.8, 1.1), (-4.0, 11.4, 1.1), (-5.4, 11.2, 1.9), (13.8, 23, 1.6), (-2.2, -21.6, 1.9), (-9.6, -4.6, 1.1)):
        cases(x, y, FLOOR, rng.uniform(-9, 9), high=h)
    fk.point('bay', 9, Y-5, FLOOR, 0)
    for i, (x, y) in enumerate(((5.0, 22.4), (3.0, 20.4), (-7.4, 20.6), (14.6, 9.0))):
        spot('stock.%d' % i, x, y, FLOOR, 0)
    spot('capture', -5.6, -4.8, FLOOR, 90)
    for i, (x, y, z, t) in enumerate(((-3.4, 1.2, FLOOR, 90), (-6.8, -17.3, FLOOR, 180), (-13.9, 1, 4, 270), (.4, -8, FLOOR, 60), (.2, 5.2, FLOOR, 60))):
        spot('work.%d' % i, x, y, z, t)
    spot('post.0', -15, -20.6, 4, 60)
    spot('post.1', -14.6, 18, 4, 270)
    spot('door', X+1.4, -6, 0, 90)
    spot('door', -X-1.4, 3.6, 0, 270)
    spot('door', -3, Y+1.4, 0, 0)
    spot('door', 4, -Y-1.4, 0, 180)
    plaque(-3, Y+.02, 4.3, .3)


@piece('Gauge tower: a white shaft with the level of the lake on it, stairs inside, a watch room on top', 14000)
def gauge():
    s = 9.4
    body = round_rect(0, 0, s, s, 1.2, 1)
    doors = [Opening(-2.6, s/2, 1.7, FLOOR, 2.7), Opening(1.2, -s/2, 1.7, FLOOR, 2.7)]
    base(body)
    floor(body, FLOOR, 1.6, slate)
    slots = [Opening(x, y, 1.1, z+1.2, z+2.3, 'open') for x, y, z in ((4.7, 1.2, 3), (-1, 4.7, 3.4), (-4.7, 0, 6), (0, -4.7, 6), (4.7, 0, 9), (-4.7, 1, 1.2))]
    wall(body, FLOOR, 12, .4, shell, plaster, doors+slots, glass, frame)
    head, t = climb(0, 0, FLOOR, 4, stone, s-.9, (12-FLOOR)/4)
    # The room at the top, wider than the shaft.
    top = round_(0, 0, 7.2, 24, math.pi/24)
    d, r_ = Vector(way(t)), Vector(way(t+90))
    run = 3/math.tan(math.radians(SLOPE))
    q = r_*((s-.9)/2-.8)+d*run*.12
    hole = (q.x, q.y, 1.95, run*.77)
    floor(top, 12, .4, slate, shade, holes=[hole], turn=t)
    well(hole, 12, t)
    spin(0, 0, [(4.7, 10.4), (5.8, 11.1), (7.2, 11.65), (7.45, 11.9), (7.45, 12.5), (7.2, 12.6)], shell, 24)
    wall(top, 12, 15.4, .3, shell, plaster, [Opening(*polar(0, 0, 7.2, 60*i+30)[:2], 5.0, 13.1, 14.7, 'open' if i % 2 else 'glass') for i in range(6)], glass, frame, pitch=1.3)
    cap(top, 15.3, ceil, False)
    lay(top, 15.3, 15.8)
    spin(0, 0, [(7.2, 15.2), (8.0, 15.5), (8.0, 15.8), (5.5, 16.8), (2.6, 17.6), (.05, 17.9)], jade, 24)
    mast(0, 0, 17.8, 6)
    dish(2.6, 1.6, 17.2, 1.2, 60)
    lamps(top, 15.2, 2, 4)
    console(-3.4, 3.8, 12, 140, 2.2)
    counter(-4.8, -2.4, 12, 2.4, 243)
    # The scale on the front: how high the lake stands, to be read from the whole town.
    box(1.9, s/2+.12, 6.6, 1.7, .2, 8.6, frame)
    box(1.9, s/2+.24, 5.0, .9, .04, 5.2, screen)
    with fine():
        for i in range(17):
            box(1.9+(.55 if i % 4 else .4), s/2+.25, 2.6+.5*i, .3 if i % 4 else .6, .05, .07, shell)
    for i in range(3):
        letters(str(4+2*i), 3.2, s/2+.02, 4.0+2.2*i, 1.0, 0, jade)
    for k in sides:
        bed_(k*6.2, 3.4, 0, 3.4, 1.2, 90, 'bough', .8)
    spot('work.0', -2.5, 2.7, 12, 320)
    spot('post.0', 4.6, 3.6, 12, 60)
    for o in doors:
        entry(body, o, FLOOR, 1.2)


@piece('Row of three homes, 27 m: stepped fronts under white scallops; one walks through the middle one and up to its roof', 12000)
def rowhouse():
    for i, (x, w, o) in enumerate(((-9, 9, 0), (0, 9, 1.2), (9, 9, .4))):
        y0, y1 = -5.0+o*.4, 5.0+o
        body = rect(x, (y0+y1)/2, w, y1-y0)
        if i != 1:
            base(body)
            g = [Opening(x-1.8, y1, 1.4, .1, 2.5)]
            shut(body, 0, 4, g+[Opening(x-4.5, (y0+y1)/2, 9, 0, 1), Opening(x+4.5, (y0+y1)/2, 9, 0, 1)][:1], wide=2.4, lit=.6)
            shut(body, 4, 3.4, (), wide=2.4, lit=.5)
            box(x-1.8, y1-.1, 1.35, 1.35, .1, 2.4, (jade, rust)[i == 2])
            box(x-1.8, y1+.5, 2.85, 2.4, 1.2, .18, wood)
            hull(body, -1, 7.4)
            cap(grow(body, -.02), 7.4, moss)
            balcony(body, nearest(body, x+1.6, y1), 3.4, 4.1, 1.4)
        else:
            base(body)
            doors = [Opening(x-1.8, y1, 1.6, FLOOR, 2.7), Opening(x+2.4, y0, 1.6, FLOOR, 2.7)]
            floor(body, FLOOR, 1.2, wood)
            wall(body, FLOOR, 7.4, .3, shell, plaster, doors+[Opening(x+1.8, y1, 2.6, 1.1, 2.7, 'glass'), Opening(x-1.6, y1, 2.6, 5.1, 6.5, 'open'), Opening(x+2, y1, 1.6, 5.1, 6.5, 'glass'), Opening(x-1.8, y0, 2.6, 1.1, 2.6, 'glass'), Opening(x, y0, 3, 5.1, 6.5, 'glass')], glass, frame)
            hole, _ = flight(x-3.2, -2.6, FLOOR, 4, 0, c=wood)
            hole2, _ = flight(x+3.2, 3.6, 4, 7.4, 180, c=wood)
            floor(grow(body, -.05), 4, .3, wood, ceil, holes=[hole])
            floor(grow(body, -.05), 7.4, .3, pave, ceil, holes=[hole2])
            well(hole, 4, 0)
            well(hole2, 7.4, 180)
            box(x-1.8, y1+.5, 2.95, 2.4, 1.2, .18, wood)
            counter(x+1.4, 1.6, FLOOR, 3, 0, .7, 2)
            rack(x+4, -1.4, FLOOR, 2.4, 90, 2.1, .5, crop=False)
            s = Set(x-1.2, 3.4, 4, 0)
            s.box(0, 0, .3, 2, 1.1, .5, canvas, .08)
            s.solid(0, 0, 0, .6, 2, 1.1)
            for o_ in doors:
                entry(body, o_, FLOOR, 1.2)
            spot('post.0', x-1.6, y1-1.4, 7.4, 0)
        # A white scallop over the front, a low coping behind which one kneels on the roof.
        lip(body, 7.4, 1.0 if i == 1 else .7, .5)
        if i == 1:
            parapet(body, 7.4, 1.0)
        if i != 1:
            blade([Vector((x, y, z)) for y, z in ((y0-.6, 7.8), (y0+1.2, 9.6), (0, 10.6), (y1-1.6, 10.1), (y1+.8, 9.0), (y1+1.9, 9.3))], (1, 0, 0), [3, 7.6, 8.6, 8.2, 5, .8], thick=.3, droop=.12)
            for k in sides:
                bar((x+k*3.2, y1-.4, 7.4), (x+k*3.0, y1-.4, 9.0), .08, frame, 5)
        with fine():
            box(x+3.6, y1+.35, .3, 1.0, .6, .6, (wood, stone, jade)[i], bevel=.04)
        plant(x+3.6, y1+.35, .5, .45, ('lupin', 'fern', 'bough')[i], 2, .9)
        solid(x+3.6, y1+.35, .3, 1, .6, .6)
        vent(x-2.6, -2.6, 7.4, 0, 1.4, 1.0, .9)
    with fine():                                          # washing between two houses, at the back
        sk.tube([(-8, -5.6, 5.4), (-3, -5.4, 5.0), (3, -5.2, 5.4)], .015, straw, 3)
        for i in range(6):
            x = -6.6+1.5*i
            face([(x, -5.45, 5.1), (x+.9, -5.45, 5.1), (x+.86, -5.5, 4.2), (x+.05, -5.5, 4.25)], (canvas, jade, shell, rust)[i % 4], (0, -1, 0))
            face([(x, -5.44, 5.1), (x+.9, -5.44, 5.1), (x+.86, -5.49, 4.2), (x+.05, -5.49, 4.25)], (canvas, jade, shell, rust)[i % 4], (0, 1, 0))


@piece('Workshop: machines and a lift under three north lights, with two ways round and a loft', 14000)
def workshop():
    w, d = 36., 22.
    X, Y = w/2, d/2
    floor(rect(0, 0, w, d), FLOOR, 1.5, slate, None, stone)
    wall([(X, Y), (-X, Y)], FLOOR, 5.4, .4, shell, plaster, [Opening(10, Y, 6.2, FLOOR, 5.0), Opening(-3, Y, 6.2, FLOOR, 5.0), Opening(-13, Y, 1.8, FLOOR, 2.7), Opening(4, Y, 3, 1.1, 2.6, 'open')], glass, frame, closed=False)
    wall([(-X, -Y), (X, -Y)], FLOOR, 5.4, .4, shell, plaster, [Opening(8, -Y, 1.8, FLOOR, 2.7), Opening(-6, -Y, 8, 1.2, 2.9, 'glass')], glass, frame, closed=False)
    wall([(X, -Y), (X, Y)], FLOOR, 5.4, .4, shell, plaster, [Opening(X, -4, 1.8, FLOOR, 2.7), Opening(X, 5, 4, 1.1, 2.6, 'glass')], glass, frame, closed=False)
    wall([(-X, Y), (-X, -Y)], FLOOR, 5.4, .4, shell, plaster, [Opening(-X, 3, 5, 1.1, 2.9, 'glass'), Opening(-X, -7, 3, 1.1, 2.6, 'open')], glass, frame, closed=False)
    # Three scoops: each a white shell that rises to glass on its front.
    for i in range(3):
        y0 = -Y+(d/3)*i
        y1 = y0+d/3
        n = 8
        prof = [(y0-.2+(d/3+.5)*q/n, 5.4+3.4*math.sin(math.pi/2*(q/n)**.8)) for q in range(n+1)]
        loft([[(x, y, z) for y, z in prof] for x in (-X-.7, X+.7)], shell, closed=False, over=True, flip=False)
        loft([[(x, y, z-.3) for y, z in prof] for x in (-X-.7, X+.7)], ceil, closed=False, over=True, flip=True)
        y, z = prof[-1]
        for k in sides:
            face([(k*(X+.7), q, r) for q, r in prof]+[(k*(X+.7), q, r-.3) for q, r in reversed(prof)], jade, (k, 0, 0))
            face([(k*X, q, r-.25) for q, r in prof]+[(k*X, y1, 5.4), (k*X, y0, 5.4)], shell, (k, 0, 0))
            face([(k*(X-.4), q, r-.25) for q, r in prof]+[(k*(X-.4), y1, 5.4), (k*(X-.4), y0, 5.4)], plaster, (-k, 0, 0))
            solid(k*(X-.2), (y0+y1)/2+1, 6.4, .4, d/3-2, 2)
        box(0, y-.05, z-.05, w+1.6, .4, .5, jade, bevel=.05)
        low = 5.4 if i == 2 else 5.5
        face([(-X, y-.3, low), (X, y-.3, low), (X, y-.3, z-.3), (-X, y-.3, z-.3)], glass, (0, 1, 0))
        with fine():
            for q in range(13):
                box(-X+w*q/12, y-.3, (low+z)/2-.1, .1, .16, z-low-.2, frame)
            for q in (-10, 0, 10):
                box(q, y0+3, 6.7, 3, .2, .08, strip)
        a, b, c = prof[0], prof[4], prof[-1]
        for p, q in ((a, b), (b, c)):
            beam((0, p[0], p[1]-.15), (0, q[0], q[1]-.15), w+1.4, .3)
        solid(0, y-.3, (low+z)/2, w, .14, z-low)
    for x in (-6.4, 6.6):
        for y in (-3.6, 3.7):
            solid(x, y, 2.8, .4, .4, 5.2)
            box(x, y, 2.8, .4, .4, 5.2, frame)
    # The loft over the store at -X, open to the hall; under it the lathe.
    s = Set(-13, -5.6, FLOOR, 90)                          # a lathe
    s.box(0, 0, .5, 4.4, 1.0, .9, jade, .06)
    s.box(-1.5, 0, 1.35, 1.2, 1.0, .9, jade, .06)
    s.solid(0, 0, 0, 1.0, 4.4, 1)
    s.solid(-1.5, 0, 1, 1.8, 1.2, 1)
    a, b = s.at(-.8, 0), s.at(1.6, 0)
    sk.tube([(a.x, a.y, FLOOR+1.45), (b.x, b.y, FLOOR+1.45)], .2, metal, 10, smooth=True)
    s = Set(-1.6, -5.4, FLOOR, 0)                         # a press
    s.box(0, 0, .5, 2.4, 1.8, 1, frame, .06)
    for k in sides:
        s.box(k*.95, 0, 1.8, .35, .9, 1.9, rust)
    s.box(0, 0, 2.9, 2.6, 1.2, .7, rust, .08)
    s.box(0, 0, 1.9, .7, .7, 1.0, metal)
    s.solid(0, 0, 0, 3.2, 2.5, 1.6)
    for k in sides:                                       # the lift in the right bay, two posts and a frame on it
        block(10+k*2.35, 2.2, FLOOR, 3.6, .4, .5, rust)
    with fine():
        box(10, 2.2, 3.7, 5.1, .3, .25, rust)
    s = Set(-3, 2.2, FLOOR, 0)
    counter(4.2, -9.6, FLOOR, 4.6, 0)
    counter(-10.6, -9.9, FLOOR, 4.6, 0)
    counter(-16.6, 6.2, FLOOR, 3.6, 90)
    rack(15.4, -9.6, FLOOR, 3.6, 0, 2.4, .9, crop=False)
    rack(3.9, 2.6, FLOOR, 4.2, 90, 2.4, .9, crop=False)
    rack(-9, 2.4, FLOOR, 4.0, 90, 2.4, .9, crop=False)
    for x, y, h in ((15.6, 8.6, 1.9), (15.8, 6.8, 1.1), (-15.6, 0, 1.6), (-8.2, 9.2, 1.1), (12.4, -4.6, 1.1)):
        cases(x, y, FLOOR, rng.uniform(-8, 8), high=h)
    spot('capture', 1.0, .4, FLOOR, 0)
    spot('bay', 10, 5.0, FLOOR, 0)
    spot('bay', -3, 5.0, FLOOR, 0)
    for i, (x, y) in enumerate(((14, 3), (2, 7), (-7, 6), (6.4, 7.6))):
        spot('stock.%d' % i, x, y, FLOOR, 0)
    for i, (x, y, t) in enumerate(((-11.6, -5.8, 270), (4.2, -8.3, 180), (-1.6, -3.7, 180), (-15.2, 6.2, 270))):
        spot('work.%d' % i, x, y, FLOOR, t)
    spot('post.0', 16, 2.2, FLOOR, 90)
    spot('door', -13, Y+1.4, 0, 0)
    spot('door', 8, -Y-1.4, 0, 180)
    spot('door', X+1.4, -4, 0, 90)


@piece('Track bridge: 26 m of plate deck on a white arch, for a gorge', 5000)
def bridge_track():
    l, w = 13., 4.3
    cap(rect(0, 0, 2*l, 2*w), .06, tarmac)
    lay(rect(0, 0, 2*l, 2*w), -.7, .06)
    cap(rect(0, 0, 2*l, 2*w), -.7, shade, False)
    for k in sides:
        box(0, k*(w+.1), -.2, 2*l, .5, 1.0, shell, bevel=.05)
        box(0, k*(w+.37), -.35, 2*l, .05, .2, jade)
        rail([(-l, k*w), (l, k*w)], .3, ochre, .95)
        solid(0, k*(w+.1), .15, 2*l, .4, .6)
        n = 14
        pts = [Vector((-12.6+25.2*i/n, k*3.0, -9+8.0*math.sin(math.pi*i/n))) for i in range(n+1)]
        for a, b in zip(pts, pts[1:]):
            m, v = (a+b)/2, b-a
            box(m.x, m.y, m.z, v.length+.08, .9, .7, shell, roll=-math.degrees(math.atan2(v.z, v.x)))
            solid(m.x, m.y, m.z, v.length, .9, .7, roll=-math.degrees(math.atan2(v.z, v.x)))
        for i in (2, 4, 10, 12):
            p = pts[i]
            box(p.x, p.y, (p.z-.7)/2, .5, .6, -.7-p.z, stone)
            solid(p.x, p.y, (p.z-.7)/2, .5, .6, -.7-p.z)
        with fine():
            for x in (-9, 0, 9):
                box(x, k*(w+.1), .5, .3, .3, .5, warm)
    for x in sides:
        block(x*12.4, 0, -13, -.6, 2.4, 9, stone)
        cap(rect(x*15, 0, 4, 11), .06, tarmac)                   # a sill without a rail: the road may turn right behind the bridge
        lay(rect(x*15, 0, 4, 11), -.7, .06)
        for a, b, w_, d in ((x*17, 0, .3, 11.3), (x*15, 5.5, 4.3, .3), (x*15, -5.5, 4.3, .3)):
            box(a, b, -.62, w_, d, 1.34, stone, bevel=.03)


@piece('Still water behind a weir, 36 by 44 m, where the ground of the world has no lattice fine enough for it', 200)
def lake():
    cap(rect(0, 0, 36.1, 44), 0, deep)            # a hand wider than their step: else light shows between two
    solid(0, 0, -1.6, 34, 42, .4)                         # the bed below it


@piece('Log boom: 16 m of tarred floats on a chain, that keeps driftwood off the gates', 2400)
def boom():
    for i in range(6):
        x = -6.8+2.72*i
        y = .25*math.sin(i*1.9)
        sk.tube([(x-1.2, y, .1), (x+1.2, y+.12, .1)], .34, (rust, wood, rust, ochre)[i % 4], 8)
        solid(x, y+.06, .1, 2.4, .6, .6)
        with fine():
            bar((x+1.2, y+.1, .12), (x+1.55, y, .12), .06, metal, 4)
    for x, l, t in ((-4, 3.4, 20), (3, 4.6, -14)):         # driftwood that it has caught
        a = math.radians(t)
        sk.tube([(x-l/2*math.cos(a), -1.0-l/2*math.sin(a), 0), (x, -.9, .12), (x+l/2*math.cos(a), -1.0+l/2*math.sin(a), .02)], .2, plank, 6)


def dir_(a):
    return Vector((*way(a), 0))


# ---- Calyx, Pollen, Fern Step ------------------------------------------------------------------------

@piece('Calyx: a white flower of seven petals on one stem over a loading island, with a gallery round the stem', 30000)
def calyx():
    # The stem: seven ribs that rise together and lean out into petals, short and long by turns.
    n = 7
    for i in range(n):
        a = 360/n*i+12
        d, s = dir_(a), dir_(a+90)
        long = i % 2 == 0
        r = 18.6 if long else 15.8
        top = 17.0 if long else 10.4
        prof = [(1.7, -1), (1.5, 3), (1.7, 6), (2.9, top*.55), (5.4, top*.73), (r*.5, top*.88), (r*.74, top*.98), (r*.92, top*1.02), (r, top*1.0)]
        wide = [1.3, 1.1, 1.2, 1.8, 4.4, 8.8, 9.4, 5.8, .5] if long else [1.3, 1.1, 1.2, 1.7, 3.8, 6.8, 7.0, 4.2, .5]
        pts = [d*x+Vector((0, 0, z)) for x, z in prof]
        blade(pts, s, wide, thick=.36, droop=.16)
        with fine():                                       # a jade midrib under each, and lights along it
            sk.tube([p-Vector((0, 0, .42)) for p in pts[2:8]], .17, jade, 6)
            for p in pts[4:7]:
                box(p.x, p.y, p.z-.62, .34, 1.5, .08, warm, a)
            for k in sides:                                # veins
                for j in (4, 5, 6):
                    q = pts[j]
                    bar(tuple(q-Vector((0, 0, .4))), tuple(q+s*k*wide[j]*.4+d*1.4-Vector((0, 0, .75+.05*wide[j]))), .05, jade, 4)
    lathe(0, 0, [(2.4, -1.4), (2.4, .7), (1.9, 1.1), (1.5, 1.4), (1.35, 8.4), (.9, 9.6), (.05, 10.2)], stone, 18)
    fk.disc_solid(0, 0, 2.3, -1, 1.1, 8)
    fk.disc_solid(0, 0, 1.8, 1.1, 8.4, 8)
    with fine():
        for i in range(9):
            a = math.tau*i/9
            lathe(.9*math.cos(a), .9*math.sin(a), [(.05, 9.4), (.09, 11.4), (.22, 11.6), (.02, 11.9)], amber, 6)
    # The gallery round it, one storey up; from it the whole loading floor is in sight, and it from below.
    ring, z = round_(0, 0, 6.4, 24, math.pi/24), 4.2
    run = z/math.tan(math.radians(SLOPE))
    hole = (0, 0, 3.7, 3.7)
    floor(ring, z, .34, deck, shade, holes=[hole])
    skirt(ring, [(-.5, z-.75), (.05, z-.6), (.22, z-.1), (.12, z+.12), (-.02, z+.02)], [shell, shell, jade, jade])
    st = 200
    e = nearest(ring, *(dir_(st)*6.4).xy)
    L = length(ring)
    path = [at(ring, (e+1.1+(L-2.2)*i/20) % L) for i in range(21)]
    rail(path, z, ochre, every=2.4)
    d = dir_(st)
    f = d*(6.3+run)
    stairs(f.x, f.y, 0, z, st+180, metal, 1.7, ochre, 'lr')
    for i in range(7):
        a = 360/7*i+12
        x, y = (dir_(a)*5.6).xy
        bar((x*.28, y*.28, 2.6), (x, y, z-.3), .12, jade, 6)
    # The island it stands on: benches, racks, what waits for the next truck.
    isle = round_(0, 0, 9.4, 28, 0)
    with fine():
        for a in range(20, 360, 45):
            p, q = dir_(a), dir_(a+18)
            face([(p.x*9.6, p.y*9.6, .05), (q.x*9.6, q.y*9.6, .05), (q.x*9.2, q.y*9.2, .05), (p.x*9.2, p.y*9.2, .05)], ochre, (0, 0, 1))
    cap(isle, .03, pave)
    for a, w in ((75, 3.2), (135, 3.2), (315, 3.2)):
        x, y = (dir_(a)*4.4).xy
        rack(x, y, .03, w, a, 2.2, .8)
    x, y = (dir_(255)*4.6).xy
    counter(x, y, .03, 3.2, 255)
    for a, r, h in ((40, 7.8, 1.9), (100, 7.8, 1.1), (166, 8, 1.9), (238, 8.2, 1.1), (290, 8, 1.9), (340, 7.4, 1.1)):
        x, y = (dir_(a)*r).xy
        cases(x, y, .03, a+rng.uniform(-10, 10), high=h, c=(shell, jade, shell)[a % 3])
    for a in (20, 118, 268):
        x, y = (dir_(a)*3.4).xy
        plant(x, y, .03, .8, 'fern', 3, .9)
    x, y = (dir_(10)*4.4).xy
    spot('capture', x, y, .03, 10)
    x, y = (dir_(255)*6.0).xy
    spot('work.0', x, y, .03, 75)
    x, y = (dir_(75)*6.0).xy
    spot('work.1', x, y, .03, 255)
    x, y = (dir_(318)*6.2).xy
    spot('work.2', x, y, .03, 138)
    for i, a in enumerate((60, 150, 220, 300)):
        x, y = (dir_(a)*8.4).xy
        spot('stock.%d' % i, x, y, .03, a)
    for i, a in enumerate((30, 290)):
        x, y = (dir_(a)*5.2).xy
        spot('post.%d' % i, x, y, z+.02, a)


@piece('Algae tanks: two glass drums of green on cradles, 14 m, with pipes, a pump and a grating to stand on', 7000)
def algae():
    for k in sides:
        x = k*3.1
        z = 3.0
        r = 2.3
        ys = (-6.6, -2.2, 2.2, 6.6)
        sk.tube([(x, -6.5, z), (x, 6.5, z)], r, glass, 20)
        for y, o in ((-6.6, -1), (6.6, 1)):
            spin_y(x, y, z, [(r+.12, 0), (r+.12, .3*o), (1.6, .75*o), (.05, .95*o)], shell, 20, o)
        for y in ys[1:3]:
            sk.tube([(x, y-.16, z), (x, y+.16, z)], r+.12, jade, 20)
        with fine():
            for i in range(9):                             # what grows in it
                y = -5.9+1.47*i
                for j in range(3):
                    lathe(x+.7*(j-1), y+.3*math.sin(i*2+j), [(.03, z-1.5), (.42, z-.5+.3*math.sin(i+j)), (.3, z+.4), (.03, z+1.2+.3*math.cos(i*3+j))], moss if (i+j) % 3 else sprout, 5)
            box(x, 0, z+r-.12, .3, 12.6, .1, cool)
        for y in ys[::3]+(0,):
            fk.tier(x, y*.86, -1, 1.3, 4.2, 1.0, 3.6, .8, stone)
            solid(x, y*.86, .8, 3.8, .9, 1.4)
        solid(x, 0, z, 2*r*.92, 13.8, 2*r*.75)
        solid(x, 0, z, 2*r*.7, 14.4, 2*r*.96)
    with fine():
        for y in (-5.6, 5.6):
            pipe([(-3.1, y, 5.2), (-3.1, y, 6.1), (3.1, y, 6.1), (3.1, y, 5.2)], .2, metal, 8)
    pump(0, 9.1, 0, 0, .8)
    floor(rect(0, -1.6, 1.5, 9.6), .36, .2, deck, metal, metal)
    rail([(-.72, 3.1), (-.72, -6.3)], .36, ochre)
    solid(0, 3.7, .09, 1.5, .8, .18)
    box(0, 3.7, .09, 1.5, .8, .18, metal)
    box(0, -7.0, .9, 1.4, .7, 1.8, frame, bevel=.06)
    solid(0, -7.0, .9, 1.4, .7, 1.8)
    with fine():
        for i in range(3):
            box(-.4+.4*i, -7.37, 1.3, .24, .05, .3, (screen, warm, screen)[i])
    spot('work.0', 0, -8.3, 0, 0)


def spin_y(x, y, z, prof, c, n, out):
    """A turned end cap whose axis lies along Y: prof as (radius, offset)."""
    rings = [[(x+r*math.cos(math.tau*i/n), y+o, z+r*math.sin(math.tau*i/n)) for i in range(n)] for r, o in prof]
    loft(rings, c, flip=out > 0)


@piece('Repair shed: one white leaf on jade posts over a lift, a bench and stock; a truck drives in at the front', 9000)
def shed():
    w, d = 20., 14.
    floor(rect(0, 0, w, d), .1, .9, slate, None, stone)
    pts = [Vector((x, 0, z)) for x, z in ((-12.4, 7.6), (-10.5, 6.6), (-6, 5.9), (0, 6.1), (5, 7.0), (9.4, 8.6), (12.2, 10.2), (13.4, 11.2))]
    blade(pts, (0, 1, 0), [9, 15.4, 17.4, 17.6, 16.4, 12, 6, .6], thick=.4, droop=.05)
    for x, y, h in ((-8.4, 5.8, 5.8), (-8.4, -5.8, 5.8), (0, -5.9, 5.6), (7.8, 5.6, 7.0), (7.8, -5.6, 7.0)):
        bar((x, y, 0), (x, y, h-.7), .17, jade, 7)
        for a in (0, 90, 180, 270):
            u = dir_(a)*1.5
            with fine():
                bar((x, y, h-1.6), (x+u.x, y+u.y, h-.45), .07, jade, 5)
        solid(x, y, h/2, .34, .34, h)
        box(x, y, .3, .8, .8, .5, stone)
        solid(x, y, .3, .8, .8, .5)
    # Two walls that shelter it, one half high.
    wall([(-w/2, d/2), (-w/2, -d/2)], .1, 4.2, .3, shell, plaster, [Opening(-w/2, 3.4, 1.7, .1, 2.7), Opening(-w/2, -2.4, 4, 1.2, 2.8, 'glass')], glass, frame, closed=False)
    wall([(-w/2, -d/2), (3.4, -d/2)], .1, 3.2, .3, shell, plaster, [Opening(-1.2, -d/2, 1.7, .1, 2.7), Opening(-6, -d/2, 3.2, 1.2, 2.6, 'open')], glass, frame, closed=False)
    lip(rect(-w/2, 0, .3, d), 4.2, .2, .2)
    # The bay with a lift of two posts, tools, tyres, an engine on a stand.
    for k in sides:
        block(3.6+k*2.5, 1.4, .1, 3.2, .4, .5, rust)
        with fine():
            box(3.6+k*2.1, 1.4, .5, .5, 2.6, .16, metal)
    counter(-6.6, -5.9, .1, 4.4, 0)
    counter(-9.2, .2, .1, 2.6, 90)
    rack(8.9, -1.6, .1, 3.4, 90, 2.3, .9, crop=False)
    rack(-1.2, -4.6, .1, 3.0, 0, 2.3, .6, crop=False)
    for x, y in ((-3.4, 5.2), (-2.2, 5.5), (-3.0, 4.2)):
        lathe(x, y, [(.62, .1), (.68, .2), (.68, .44), (.62, .54), (.3, .54), (.3, .2)], frame, 12)
        if (x, y) != (-2.2, 5.5):
            lathe(x+.05, y, [(.62, .56), (.68, .66), (.68, .9), (.62, 1.0), (.3, 1.0), (.3, .6)], frame, 12)
    solid(-3.0, 5.0, .6, 1.8, 1.8, 1.0)
    s = Set(-5.2, 1.4, .1, 20)
    s.box(0, 0, .5, 1.6, .9, .12, rust)
    s.box(0, 0, .95, 1.1, .7, .8, metal, .08)
    s.box(.2, 0, 1.5, .5, .5, .4, jade, .06)
    s.solid(0, 0, .1, 1.6, 1.6, .9)
    cases(8.6, 5.0, .1, 6, high=1.1)
    with fine():
        for x in (-5, 3.6):
            box(x, 0, 5.45, 3.2, .24, .08, strip)
            for k in sides:
                bar((x+k*1.4, 0, 5.5), (x+k*1.4, 0, 6.1), .02, frame, 4)
        for i in range(5):
            box(-7.6+.8*i, -6.78, 2.4, .1, .08, .5+.2*(i % 3), (metal, rust)[i % 2])
    block(-7.1, 4.1, .1, 2.8, .16, 4.8, plank)              # a screen of boards with tools on it
    with fine():
        for i in range(5):
            box(-7.0, 2.3+.55*i, 1.6, .06, .1, .5+.15*(i % 3), (metal, rust)[i % 2])
    spot('bay', 3.6, 2.6, .1, 0)
    spot('work.0', -6.6, -4.6, .1, 180)
    spot('work.1', -5.0, 2.8, .1, 200)
    spot('stock.0', 7.2, -4.2, .1, 0)
    spot('stock.1', -1.4, -3.2, .1, 0)
    spot('door', -w/2-1.4, 3.4, 0, 270)
    spot('door', -1.2, -d/2-1.4, 0, 180)


@piece('Pollen gate: a jade lattice arch of 44 m over the highway, a guard room in each white foot and a walk over it', 30000)
def pollenarch():
    half, high, n = 18.5, 13.0, 22
    P = lambda t, r=0, y=0: Vector(((half+r)*math.cos(t), y, 1.5+(high+r)*math.sin(t)))
    ang = [math.pi*(i/n) for i in range(n+1)]
    for y in sides:                                        # two lattice bows with ties between
        for r in (-.9, 1.1):
            sk.tube([P(t, r, y*2.0) for t in ang], .3 if r > 0 else .24, jade, 7, smooth=True)
        with fine():
            for i in range(n):
                bar(tuple(P(ang[i], -.9, y*2)), tuple(P(ang[i+1], 1.1, y*2)), .1, jade, 5)
                bar(tuple(P(ang[i], 1.1, y*2)), tuple(P(ang[i+1], -.9, y*2)), .1, jade, 5)
    with fine():
        for i in range(1, n, 2):
            bar(tuple(P(ang[i], 1.1, -2)), tuple(P(ang[i], 1.1, 2)), .12, jade, 5)
            bar(tuple(P(ang[i], 1.1, -2)), tuple(P(ang[i+1], 1.1, 2)), .07, jade, 4)
        for i in (8, 11, 14):
            q = P(ang[i], -1.2)
            box(q.x, 0, q.z, 1.0, 1.0, .3, warm, roll=90-math.degrees(ang[i]))
    for a, b in zip(ang[::2], ang[2::2]):
        u, v = P(a), P(b)
        d = v-u
        if (u.z+v.z)/2 > 6:
            solid(*((u+v)/2), d.length+.1, 4.4, 2.2, 0, 0, -math.degrees(math.atan2(d.z, d.x)))
    # The feet: guard rooms with stairs to the walk.
    z = 6.2
    for k in sides:
        x = k*18.2
        body = round_rect(x, 0, 7.4, 9.0, 1.4, 1.0)
        doors = [Opening(x-k*3.7, -2.2, 1.6, FLOOR, 2.7), Opening(x, -4.5, 1.6, FLOOR, 2.7)]
        looks = [Opening(x-k*3.7, 2, 2.4, 1.2, 2.2, 'open'), Opening(x, 4.5, 3, 1.2, 2.2, 'open'), Opening(x+k*3.7, 0, 2.4, 1.2, 2.2, 'open')]
        base(body)
        floor(body, FLOOR, 1.6, slate)
        wall(body, FLOOR, z-.3, .45, shell, plaster, doors+looks, glass, frame)
        lip(body, z-.3, .5, .5)
        rise = z-FLOOR
        run = rise/math.tan(math.radians(SLOPE))
        sx = x+k*4.75
        stairs(sx, 3.0-run, 0, z, 0, metal, 1.6, ochre, 'r' if k > 0 else 'l')
        floor(rect(sx-k*.2, 3.9, 2.1, 1.9), z, .3, deck, metal, metal)
        rail([(sx+k*.85, 3.0), (sx+k*.85, 4.8), (sx-k*.8, 4.8)], z, ochre)
        block(sx+k*.6, 4.4, -.4, z-.3, .24, .24, frame)
        floor(grow(body, -.05), z, .35, pave, ceil)
        # A screen of shell with loopholes round the top.
        wall(grow(body, .12), z, z+1.3, .3, shell, shell, [Opening(x-k*3.8, 0, 2.6, z, z+1.4), Opening(x+k*3.8, 3.0, 1.5, z, z+1.4)]+[Opening(x+u, k2*4.6, 1.3, z+.7, z+1.4) for u in (-1.6, 1.6) for k2 in sides], None, None)
        counter(x+k*.2, -.4, FLOOR, 2.2, 90 if k > 0 else 270)
        for e in doors:
            entry(body, e, FLOOR, 1.2)
        spot('post.%d' % (0 if k < 0 else 1), x-k*1.6, 3.2, z+.02, 0)
        spot('post.%d' % (2 if k < 0 else 3), x-k*2.2, 2.2, FLOOR, 270 if k > 0 else 90)
        for yy in sides:
            ivy(x+k*1.2, yy*4.55, .1, 2.6, 0 if yy > 0 else 180)
    # The walk between them, hung from the bows.
    floor(rect(0, 0, 29.4, 2.4), z, .3, deck, metal, jade)
    for y in sides:
        rail([(-14.4, y*1.15), (14.4, y*1.15)], z, ochre)
        with fine():
            for x in (-11, -6.5, -2, 2, 6.5, 11):
                t = math.acos(x/(half-.9))
                bar((x, y*1.2, z), (x, y*2, 1.5+(high-.9)*math.sin(t)), .035, metal, 4)
    for x in (-7.2, 0, 7.2):
        box(x, .95, z+.55, 3.0, .1, 1.0, shell, bevel=.03)
        solid(x, .95, z+.55, 3, .14, 1.0)
    box(0, 1.4, z-.55, 7.5, .2, .9, jade, bevel=.05)
    with fine():
        for i in range(5):
            lathe(-2.8+1.4*i, 1.5, [(.02, z-.8), (.26, z-.55), (.02, z-.3)], amber, 6)


@piece('Pollen fins: five sails of yellow gauze up to 17 m high on a raised walk, that comb the wind', 14000)
def pollenfins():
    z = 3.2
    n = 5
    for i in range(n):
        x = -14+7*i
        h = (12.6, 14.6, 16.8, 15.4, 13.2)[i]
        # A quarter ellipse: a bow of jade from the foot over the top to the walk's far side.
        bow = [Vector((x, 4.3-8.0*(1-math.cos(t)), z+(h-z)*math.sin(t))) for t in [math.pi/2*j/10 for j in range(11)]]
        sk.tube([Vector((x, 4.6, -.6)), *bow], .26, jade, 8, smooth=True)
        back = [Vector((x, -3.7, -.6)), Vector((x, -3.7, h))]
        sk.tube(back, .2, jade, 7)
        beam(back[0], back[1], .4, .4)
        for a, b in zip(bow[::3], bow[3::3]):
            beam(a, b, .5, .5)
        rows = []
        for j in range(11):                                # the gauze between bow and mast
            y0 = bow[j].y-.2
            rows.append([Vector((x+.18*math.sin(j*.9+i), y0+(-3.55-y0)*q/4, bow[j].z)) for q in range(5)])
        for up in (False, True):
            loft([[p+Vector((.02 if up else -.02, 0, 0)) for p in r] for r in rows], veil, closed=False, flip=up)
        solid(x, -.4, z+(h-z)*.42, .16, 6.4, (h-z)*.8)
        with fine():
            for j in range(1, 10, 2):
                bar(tuple(rows[j][0]), tuple(rows[j][4]), .05, frame, 4)
            for j in range(26):                            # what has caught in it
                q, r = rng.uniform(.06, .92), rng.randrange(1, 9)
                p = rows[r][0].lerp(rows[r][4], q)
                box(x, p.y, p.z+rng.uniform(-.5, .5), .16, rng.uniform(.2, .7), rng.uniform(.2, .8), pollen, 0)
        fk.tier(x, 4.6, -1.4, .9, 1.7, 1.7, 1.2, 1.2, stone)
        fk.tier(x, -3.7, -1.4, .9, 1.7, 1.7, 1.2, 1.2, stone)
        with fine():
            lathe(x, .4, [(1.2, z-1.6), (.4, z-.5), (.36, z-.3)], metal, 10, )
    # The walk along them, behind it who has the fins as a parapet.
    floor(rect(0, -5.4, 33, 2.6), z, .3, deck, metal, metal)
    rail([(-16.4, -6.6), (16.4, -6.6)], z, ochre)
    rail([(-16.4, -4.2), (16.4, -4.2)], z, ochre)
    run = z/math.tan(math.radians(SLOPE))
    stairs(-16.4-run, -5.4, 0, z, 90, metal, 1.7, ochre, 'lr')
    stairs(16.4+run, -5.4, 0, z, 270, metal, 1.7, ochre, 'lr')
    for x in range(-15, 16, 6):
        bar((x, -5.4, -.4), (x, -5.4, z-.3), .14, frame, 6)
        solid(x, -5.4, 1.3, .28, .28, 3)
    # Below: hoppers, sieves to clean, sacks.
    for x in (-10.5, 3.5):
        lathe(x, 1.4, [(1.3, 2.6), (1.3, 1.9), (.3, .8), (.3, .5)], metal, 12)
        fk.disc_solid(x, 1.4, 1.2, .5, 2.6, 6)
        with fine():
            lathe(x, 1.4, [(1.25, 2.5), (.02, 2.75)], pollen, 12)
            for a in (45, 135, 225, 315):
                u = dir_(a)
                bar((x+u.x*1.15, 1.4+u.y*1.15, 0), (x+u.x*1.15, 1.4+u.y*1.15, 2.2), .05, frame, 4)
    counter(-3.4, 2.6, 0, 3.2, 180)
    for k, (x, y) in enumerate(((10.6, 2.2), (-6.7, .6))):
        lathe_y(x, y, 1.1, .95, .16, pollen, metal)
        solid(x, y, 1.0, 1.9, .3, 2)
        with fine():
            for s in sides:
                bar((x+s*.8, y+.5, 0), (x+s*.6, y, 1.6), .05, wood, 4)
    cases(13.2, 1.2, 0, 8, c=jade)
    for i in range(4):
        sack(-12.6+rng.uniform(-.2, .2)+.7*i, 3.0+rng.uniform(-.2, .2), 0)
    spot('work.0', -3.4, 1.3, 0, 0)
    spot('work.1', 10.6, .9, 0, 0)
    spot('post.0', -10.5, -5.4, z+.02, 0)
    spot('post.1', 10.5, -5.4, z+.02, 0)


def lathe_y(x, y, z, r, deep, c, rim):
    """A sieve on edge, its face to Y."""
    n = 16
    for o in sides:
        face([(x+r*math.cos(math.tau*i/n), y+o*deep*.3, z+r*math.sin(math.tau*i/n)) for i in range(n)], c, (0, o, 0))
    sk.tube([(x, y-deep, z), (x, y+deep, z)], r+.06, rim, n)


def sack(x, y, z, c=canvas):
    lathe(x, y, [(.02, z), (.34, z+.02), (.4, z+.3), (.33, z+.62), (.12, z+.74), (.16, z+.86), (.02, z+.84)], c, 8)
    solid(x, y, z+.4, .66, .66, .8)


@piece('Power house: two humming drums under white petals, a switch room between them', 9000)
def powerhouse():
    body = round_rect(0, -1.4, 7, 6.4, 1.2, 1)
    doors = [Opening(0, 1.8, 1.8, FLOOR, 2.7), Opening(-2, -4.6, 1.6, FLOOR, 2.7)]
    base(body)
    floor(body, FLOOR, 1.3, slate)
    wall(body, FLOOR, 3.6, .35, shell, plaster, doors+[Opening(3.5, -1.4, 2.6, 1.2, 2.4, 'open'), Opening(1.3, -4.6, 2.2, 1.2, 2.6, 'glass')], glass, frame)
    cap(body, 3.4, ceil, False)
    lay(body, 3.4, 3.9)
    cap(grow(body, -.03), 3.9, moss)
    lip(body, 3.6, .5, .5)
    console(1.2, -3.9, FLOOR, 180, 2.4)
    for k in sides:
        x = k*6.6
        lathe(x, 0, [(2.5, -1), (2.5, .5), (2.1, .6), (2.1, 3.9), (1.9, 4.3), (.6, 4.7)], jade, 20)
        fk.disc_solid(x, 0, 2.4, 0, .5, 8)
        fk.disc_solid(x, 0, 2.05, .5, 4.4, 8)
        spin(x, 0, [(2.13, 1.4), (2.2, 1.4), (2.2, 1.7), (2.13, 1.7)], warm, 20)
        spin(x, 0, [(2.13, 2.9), (2.24, 2.9), (2.24, 3.2), (2.13, 3.2)], metal, 20)
        for i in range(5):
            a = 72*i+k*18
            d, s = dir_(a), dir_(a+90)
            o = Vector((x, 0, 0))
            blade([o+d*.5+Vector((0, 0, 4.5)), o+d*1.7+Vector((0, 0, 5.2)), o+d*2.9+Vector((0, 0, 5.0)), o+d*3.6+Vector((0, 0, 5.5))], s, [.9, 2.2, 2.0, .3], thick=.16, droop=.15, hard=False)
        lay(round_(x, 0, 2.6, 12, 0), 4.6, 5.0)
        pipe([(k*4.5, -1.6, 2.4), (k*3.4, -1.6, 2.4)], .3, metal, 8)
        with fine():
            pipe([(x, 2.2, .9), (x, 3.4, .9), (x, 3.4, -.3)], .16, ochre, 7)
    mast(2.4, -3.2, 3.9, 5)
    spot('work.0', 1.2, -2.7, FLOOR, 180)
    spot('post.0', -1.4, -.4, FLOOR, 0)
    for o in doors:
        entry(body, o, FLOOR, 1.2)


@piece('Fern house: a great glasshouse in three naves with a truck hall at its end, a gallery down the middle and stairs to a walk on its roof', 30000)
def fernhouse():
    # 54 wide, 30 deep. The naves run along X; the packing hall is the end at -X, its bays look to the front.
    X, Y = 27., 15.
    floor(rect(0, 0, 54, 30), FLOOR, 1.7, slate, None, stone)
    h = 3.2                                                 # the walls the glass stands on
    front = [Opening(-22, Y, 5.6, FLOOR, 4.8), Opening(-14, Y, 5.6, FLOOR, 4.8), Opening(-5, Y, 1.9, FLOOR, 2.7)]
    wall([(-10, Y), (-X, Y)], FLOOR, 6, .5, shell, plaster, front[:2], glass, frame, closed=False)
    wall([(X, Y), (-10, Y)], FLOOR, h, .5, shell, plaster, [front[2], Opening(4, Y, 5, 1.1, 2.4, 'open'), Opening(12, Y, 5, 1.1, 2.4, 'glass'), Opening(20, Y, 5, 1.1, 2.4, 'open')], glass, frame, closed=False)
    wall([(X, -Y), (X, Y)], FLOOR, h, .5, shell, plaster, [Opening(X, 0, 1.9, FLOOR, 2.7), Opening(X, -10, 4, 1.1, 2.4, 'glass'), Opening(X, 10, 4, 1.1, 2.4, 'glass')], glass, frame, closed=False)
    wall([(-10, -Y), (X, -Y)], FLOOR, h, .5, shell, plaster, [Opening(14, -Y, 1.9, FLOOR, 2.7), Opening(-2, -Y, 5, 1.1, 2.4, 'open'), Opening(6, -Y, 5, 1.1, 2.4, 'glass'), Opening(22, -Y, 5, 1.1, 2.4, 'glass')], glass, frame, closed=False)
    wall([(-X, -Y), (-10, -Y)], FLOOR, 6, .5, shell, plaster, [Opening(-18, -Y, 1.9, FLOOR, 2.7)], glass, frame, closed=False)
    wall([(-X, Y), (-X, -Y)], FLOOR, 6, .5, shell, plaster, [Opening(-X, -4, 5, 1.1, 2.6, 'open')], glass, frame, closed=False)
    # Three vaults of glass, the middle one higher, between white ribs that come down to the ground as roots.
    def bow(x, y0, r, z, s, c, wide, deep, out=0):
        n = 14
        pts = [Vector((x, y0+r*math.cos(math.pi*i/n), z+r*s*math.sin(math.pi*i/n))) for i in range(n+1)]
        ring = [[p+Vector((dx, 0, 0))+(p-Vector((x, y0, z))).normalized()*q for p in pts] for dx, q in ((-wide/2, -deep/2), (-wide/2, deep/2), (wide/2, deep/2), (wide/2, -deep/2))]
        loft([ring[0], ring[1], ring[2], ring[3], ring[0]], c, closed=False, smooth=False, over=True)
        return pts
    naves = ((0, 5.4, 6.0, 1.05), (10.2, 4.8, h, .92), (-10.2, 4.8, h, .92))
    for y0, r, z, s in naves:
        for x0, x1 in ((-10, X),):
            n = 14
            arc_ = [(y0+r*math.cos(math.pi*i/n), z+r*s*math.sin(math.pi*i/n)) for i in range(n+1)]
            for up in (False, True):
                k = .03 if up else 0
                loft([[(x, y, q-k) for y, q in arc_] for x in (x0, x1)], glass, closed=False, flip=up, over=True)
            for a, b in zip(arc_[::2], arc_[2::2]):
                beam(((x0+x1)/2, *a), ((x0+x1)/2, *b), x1-x0, .16)
        for i, x in enumerate(range(-10, 28, 6)):
            pts = bow(min(x, X-.4), y0, r+.12, z, s, shell, .8, .5)
        for i in range(-7, 27, 6):
            with fine():
                bow(i, y0, r+.04, z, s, frame, .16, .2)
        with fine():
            for i in (3, 5, 7, 9, 11):
                a = arc_[i]
                box((X-10)/2, a[0], a[1]+.02, 36.6, .09, .12, frame)
        n = 12
        for x, o in ((X-.25, 1),):
            f = [(x, y0+(r-.1)*math.cos(math.pi*i/n), z+(r-.1)*s*math.sin(math.pi*i/n)) for i in range(n+1)]
            face(f, glass, (o, 0, 0))
            solid(x, y0, z+r*s*.42, .2, r*1.6, r*s*.8)
    for y in (-5.4, 5.4):                                   # what carries the middle nave
        box((X-10)/2, y, 6.0, 37, .5, .5, shell, bevel=.05)
        solid((X-10)/2, y, 6.0, 37, .5, .5)
        for up in (0, 1):
            face([(-10, y, h), (X, y, h), (X, y, 5.8), (-10, y, 5.8)], glass, (0, 1 if up else -1, 0))
        for x in range(-4, 27, 6):
            block(x, y, FLOOR, 6, .5, .5, shell)
            for k in sides:
                with fine():
                    sk.tube([(x, y, 4.2), (x+k*.9, y, 5.0), (x+k*2.2, y, 5.7)], .12, jade, 6)
        solid((X-10)/2, y, 4.6, 37, .14, 2.2)
    # The hall's own roof: three white leaves that rise to the front, a walk on it behind a parapet.
    floor(rect(-18.5, 0, 17, 30), 6.3, .4, pave, ceil, shell)
    roof = rect(-18.5, 0, 17, 30)
    lip(roof, 5.9, .4, .5)
    parapet(roof, 6.3, 1.05, gaps=[Opening(-X, 11.6, 1.7, 6.3, 7.4)])
    wall([(-10, -Y), (-10, Y)], FLOOR, 6, .4, plaster, plaster, [Opening(-10, 0, 3.4, FLOOR, 3.2), Opening(-10, 9.6, 1.8, FLOOR, 2.7), Opening(-10, -9, 3.4, 1.1, 2.6, 'open')], glass, frame, closed=False)
    for i, x in enumerate((-24, -18.5, -13)):
        blade([Vector((x, y, z)) for y, z in ((-13.6, 7.6), (-11, 9.2), (-5, 10.0), (2, 10.4), (8, 11.0), (13, 12.6), (16.6, 14.8), (18, 16.2))], (1, 0, 0), [1.6, 4.4, 5.6, 5.7, 5.5, 4.4, 2.4, .3], thick=.3, droop=.1)
        for y, z in ((-9, 9.2), (7, 10.4)):
            block(x, y, 6.3, z, .36, .36, jade)
    # Up to the roof: inside from the gallery, outside at the back.
    run = 6.2/math.tan(math.radians(SLOPE))
    g = 3.4
    floor(rect(8.5, 0, 36, 2.6), g, .25, deck, metal, metal)
    r1 = (g-FLOOR)/math.tan(math.radians(SLOPE))
    rail([(-9.6, 1.25), (26.2, 1.25)], g, ochre)
    rail([(-9.6, -1.25), (20.2, -1.25)], g, ochre)
    rail([(22.4, -1.25), (26.2, -1.25)], g, ochre)
    stairs(21.3, -1.25-r1, FLOOR, g, 0, metal, 1.7, ochre, 'lr')
    for x in range(-6, 27, 6):
        block(x, 0, FLOOR, g-.25, .22, .22, frame)
    stairs(-X-1.45, 13.4-3-run, 0, 6.3, 0, metal, 1.7, ochre, 'l')
    floor(rect(-X-1.15, 11.6, 2.5, 2.6), 6.3, .3, deck, metal, metal)
    rail([(-X-2.3, 10.4), (-X-2.3, 12.8), (-X-.3, 12.8)], 6.3, ochre)
    # Ferns: long tables, hanging baskets, tree ferns in the middle.
    for y in (-11.8, -8.4, 8.4, 11.8):
        for j, x in enumerate((-5.5, 1.2, 7.9, 17.0, 23.0)):
            if (y, j) in ((8.4, 0), (11.8, 0), (-11.8, 3), (-8.4, 3)):
                continue
            block(x, y, FLOOR, .95, 4.6, 1.3, stone if j % 2 else wood)
            for q in range(4):
                plant(x-1.7+1.15*q, y, .95, .62, 'fern', 3 if q % 2 else 2, .95)
    for x, y in ((-4, 3.4), (4, -3.4), (10, 3.4), (16, 3.2), (24, 3.6)):
        lathe(x, y, [(1.0, FLOOR), (1.05, .7), (.9, .7)], shell, 12)
        fk.disc_solid(x, y, 1.0, FLOOR, .7, 6)
        with fine():
            bar((x, y, .6), (x, y, 2.7), .13, bark, 6)
            for a in range(0, 360, 45):
                plant(x+.35*math.cos(math.radians(a)), y+.35*math.sin(math.radians(a)), 2.4, .95, 'fern', 1, .8)
        solid(x, y, 1.6, .3, .3, 2)
    with fine():
        for x in range(-7, 26, 6):
            for y in (-10, 10):
                bar((x, y, 5.6), (x, y, 7.4), .015, frame, 3)
                lathe(x, y, [(.02, 5.1), (.32, 5.35), (.36, 5.6)], straw, 8)
                plant(x, y, 5.55, .5, 'fern', 2, .5)
            box(x+3, 0, 10.6, .24, 3, .1, strip)
    # The hall: stock, a sorting table, the scale.
    counter(-14.6, -3.4, FLOOR, 4.4, 0)
    counter(-22.6, -11.6, FLOOR, 4.4, 0)
    rack(-25.9, -9.4, FLOOR, 4, 90, 2.4, .9)
    rack(-25.9, 3.6, FLOOR, 4, 90, 2.4, .9)
    rack(-18, -7.4, FLOOR, 4.4, 90, 2.4, .9)
    for x, y, q in ((-18, 12.8, 1.9), (-18, 11.2, 1.1), (-11.4, 6.2, 1.9), (-11.4, 4.4, 1.1), (-20.4, .4, 1.1), (-24.8, 0, 1.9), (-12, -12.6, 1.9), (-13.6, -12.8, 1.1)):
        cases(x, y, FLOOR, rng.uniform(-8, 8), high=q, c=(shell, jade, canvas)[int(abs(x)+y) % 3])
    with fine():
        for x in (-22, -14):
            for y in (-8, 0, 8):
                box(x, y, 5.8, 3.2, .3, .1, strip)
    spot('bay', -22, 10.2, FLOOR, 0)
    spot('bay', -14, 10.2, FLOOR, 0)
    for i, (x, y) in enumerate(((-22, 1.8), (-15, 1.6), (-23.4, -6.4), (-13, -7))):
        spot('stock.%d' % i, x, y, FLOOR, 0)
    spot('capture', 1.6, 2.4, FLOOR, 90)
    for i, (x, y, z, t) in enumerate(((-14.6, -2.1, FLOOR, 180), (1.2, 10.1, FLOOR, 0), (7.9, -10.1, FLOOR, 180), (17.4, 10.1, FLOOR, 0), (-22.6, -10.3, FLOOR, 180))):
        spot('work.%d' % i, x, y, z, t)
    spot('post.0', 14, 0, g+.02, 90)
    spot('post.1', -17, 12.6, 6.32, 0)
    spot('roof', -20, 0, 6.32, 0)
    for x, y, t in ((-5, Y+1.4, 0), (X+1.4, 0, 90), (14, -Y-1.4, 180), (-18, -Y-1.4, 180)):
        spot('door', x, y, 0, t)
    plaque(-18, Y+.02, 5.4, .3)


@piece('Fern crozier: a white fiddlehead of 27 m that uncurls over the market, with lamps along it', 30000)
def crozier():
    pts, wide = [], []
    n = 15
    for i in range(n+1):                                   # the stem: straight, then it leans
        t = i/n
        pts.append(Vector((-1.4+3.0*math.sin(t*1.5)-3.0*t*t*.5, 0, -1+20*t)))
        wide.append(3.2-1.5*t)
    m = 34
    c = pts[-1]+Vector((5.4, 0, 1.6))
    a0 = math.atan2((pts[-1]-c).z, (pts[-1]-c).x)
    r0 = (pts[-1]-c).length
    for i in range(1, m+1):                                # the curl
        t = i/m
        a = a0-t*math.radians(590)
        r = r0*(1-t)**.85+.45
        pts.append(Vector((c.x+r*math.cos(a), 0, c.z+r*math.sin(a))))
        wide.append(1.7-1.15*t)
    # A square section with a jade spine, thinner towards the tip.
    rows = []
    for i, p in enumerate(pts):
        t = (pts[min(i+1, len(pts)-1)]-pts[max(i-1, 0)]).normalized()
        nrm = Vector((-t.z, 0, t.x))
        w, d = wide[i]*.62, wide[i]*.5
        rows.append([p+nrm*d*u+Vector((0, w*v, 0)) for u, v in ((1, .45), (.5, 1), (-.6, 1), (-1, .5), (-1, -.5), (-.6, -1), (.5, -1), (1, -.45))])
    for k, col in enumerate((shell, shell, shade, jade, shade, shell, shell, jade)):
        loft([[r[k], r[(k+1) % 8]] for r in rows], col, closed=False, smooth=True, flip=False)
    face([tuple(q) for q in rows[-1]], shell, tuple(pts[-1]-pts[-2]))
    for a, b, w in zip(pts[::2], pts[2::2], wide[::2]):
        beam(a, b, w*1.1, w*.9)
    # Leaflets along the back of the stem and the curl, as on a young fern; a lamp under each other one.
    for i in range(5, len(pts)-6):
        t = (pts[i+1]-pts[i-1]).normalized()
        nrm = Vector((-t.z, 0, t.x))
        s = (.3+1.15*min(1, (len(pts)-i)/30))*(1 if i > 9 else .8)
        p = pts[i]+nrm*wide[i]*.45
        for k in sides:
            q = p+nrm*s*.7+Vector((0, k*s*.9, 0))+t*s*.25
            tip = p+nrm*s*1.0+Vector((0, k*s*1.7, 0))+t*s*.9
            for f in (1, -1):
                face([tuple(p+Vector((0, k*.1, 0))), tuple(q-t*s*.42), tuple(tip), tuple(q+t*s*.42)], sprout if f > 0 else jade, tuple(nrm*f))
        if i % 4 == 1:
            q = pts[i]-nrm*wide[i]*.55
            lathe(q.x, q.y, [(.02, q.z-.5), (.2, q.z-.3), (.2, q.z-.05), (.02, q.z)], warm, 6)
    fk.tier(-1.3, 0, -1.6, 1.1, 7, 7, 5.6, 5.6, stone)
    ring = round_(-1.3, 0, 5.2, 20, 0)
    skirt(ring, [(0, 0), (0, .62), (-.1, .7), (-.75, .7), (-.8, .4)], [stone, stone, wood, stone])
    for a in range(0, 360, 30):
        x, y = -1.3+4.9*math.cos(math.radians(a)), 4.9*math.sin(math.radians(a))
        solid(x, y, .35, .9, 2.7, .7, a and -a)
    cap(grow(ring, -.8), .45, soil)
    for i in range(20):
        a, r = i*2.39996, rng.uniform(3.1, 4.0)
        plant(-1.3+r*math.cos(a), r*math.sin(a), .4, rng.uniform(.5, .8), 'fern', 3, .9)


@piece('Fern bed, 10 m: a rough stone wall to the chest, soil, rows of ferns, a drain pipe', 3000)
def fernbed():
    w, d = 10., 3.2
    fk.tier(0, 0, -1.2, .95, w+.3, d+.3, w, d, stone)
    cap(rect(0, 0, w-.6, d-.6), .97, soil)
    with fine():
        for k in sides:
            for i in range(6):
                box(-4.2+1.7*i+rng.uniform(-.2, .2), k*(d/2+.02), rng.uniform(.25, .7), rng.uniform(.8, 1.4), .1, .3, mud if i % 2 else stone, bevel=.03)
        bar((-4.7, d/2+.05, .4), (4.7, d/2+.05, .4), .06, metal, 5)
    for i in range(7):
        for y in (-.75, .05, .8):
            plant(-4.2+1.4*i+rng.uniform(-.25, .25), y+rng.uniform(-.15, .15), .95, rng.uniform(.55, .85), 'fern', 3 if y else 2, rng.uniform(.7, 1.1))
    for i in range(5):
        tuft(-4.4+2.2*i+rng.uniform(-.5, .5), d/2+.25, 0, rng.uniform(.2, .4))
    box(4.6, d/2+.3, .3, .7, .5, .6, wood, bevel=.04)


@piece('Drained channel, 8 m: a stone floor between walls to the shoulder, that one runs along unseen', 2200)
def drain():
    floor(rect(0, 0, 3.0, 8), .04, .6, stone, None, stone)
    with fine():
        for i in range(4):
            box(0, -3+2*i, .05, .5, 1.6, .03, mud)
    for k in sides:
        x = k*1.9
        fk.tier(x, 0, -.8, 1.5, 1.0, 8, .8, 8, stone)
        box(x, 0, 1.55, .96, 8, .14, shade, bevel=.03)
        for i in range(5):
            y = -3.4+1.7*i+rng.uniform(-.4, .4)
            plant(x+k*.2, y, 1.6, rng.uniform(.4, .7), 'fern' if i % 3 else 'bough', 2, .7)
            if i % 2:
                tuft(x-k*.42, y, 1.35, rng.uniform(.25, .45))


@piece('Footbridge of 7 m over a drained channel, a low white bow with jade rails', 2200)
def footbridge():
    n = 8
    pts = [(-3.6+7.2*i/n, .05+.85*math.sin(math.pi*i/n)) for i in range(n+1)]
    for (x, z), (u, v) in zip(pts, pts[1:]):
        face([(x, -1.1, z), (u, -1.1, v), (u, 1.1, v), (x, 1.1, z)], plank, (0, 0, 1))
        face([(x, -1.1, z-.3), (u, -1.1, v-.3), (u, 1.1, v-.3), (x, 1.1, z-.3)], shade, (0, 0, -1))
        for k in sides:
            face([(x, k*1.1, z-.3), (u, k*1.1, v-.3), (u, k*1.1, v), (x, k*1.1, z)], jade, (0, k, 0))
        beam((x, 0, z-.15), (u, 0, v-.15), 2.2, .3)
    for k in sides:
        with fine():
            sk.tube([(x, k*1.05, z+1.0) for x, z in pts], .06, ochre, 6)
            sk.tube([(x, k*1.05, z+.55) for x, z in pts], .035, ochre, 5)
            for x, z in pts[::2]:
                bar((x, k*1.05, z), (x, k*1.05, z+1.0), .05, ochre, 5)
        for a, b in zip(pts[::4], pts[4::4]):
            beam((a[0], k*1.05, a[1]+.5), (b[0], k*1.05, b[1]+.5), .1, 1.0)
        for x in (-3.4, 3.4):
            block(x, k*1.35, -.6, .5, .6, .5, stone)


@piece('Compost bay, 9 m: a warm heap between sleeper walls, with a barrow, a fork and a vent pipe', 2600)
def compost():
    for k in sides:
        block(k*4.3, 0, -.6, 1.5, .4, 6, stone)
    block(0, -2.9, -.6, 1.9, 8.6, .4, stone)
    rows = []
    for j in range(6):
        y = -2.7+.98*j
        rows.append([(x, y+rng.uniform(-.1, .1), max(.02, (1.55-.26*j)*(1-abs(x/4.1)**3)+rng.uniform(-.14, .14))) for x in (-4.1, -3, -2, -1, 0, 1, 2, 3, 4.1)])
    loft(rows, soil, closed=False)
    for j in range(5):
        solid(0, -2.2+.98*j, .7-.13*j, 7.6-.2*j, 1, 1.4-.26*j)
    with fine():
        for i in range(26):
            x, y = rng.uniform(-3.6, 3.6), rng.uniform(-2.5, 1.4)
            box(x, y, max(.1, 1.28-.265*(y+2.7))*(1-abs(x/4.1)**3)+.06, rng.uniform(.2, .6), .08, .05, (straw, moss, plank)[i % 3], rng.uniform(0, 180))
        for x in (-2, 2):
            bar((x, -1.6, .8), (x, -1.6, 2.7), .1, metal, 6)
        bar((3.2, 1.0, .2), (3.5, .2, 1.9), .03, wood, 5)
    plant(-3.4, -1.9, 1.0, .7, 'fern', 2, .8)
