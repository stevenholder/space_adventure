# Part of frontier_assembly.py: what stands between the buildings.

def fir(h, r, rings, seed_=0, bare=.12):
    """A dark evergreen: whorls of hanging sprays round a trunk."""
    lathe(0, 0, [(.045*h**.8, -.6), (.034*h**.8, h*.1), (.02*h**.8, h*.6), (.02, h*.97)], bark, 7)
    solid(0, 0, h*.32, .05*h**.8, .05*h**.8, h*.64+.6)
    for i in range(rings):
        q = i/(rings-1)
        z = h*(bare+(.93-bare)*q**.86)
        reach = r*(1-q)**.72*(.92+.08*math.sin(i*2.4))+.5
        n = max(4, round((7 if r > 3 else 6)*(1-.4*q)))
        turn = i*2.4
        for k in range(n):
            a = turn+math.tau*k/n+rng.uniform(-.16, .16)
            d = Vector((math.cos(a), math.sin(a), 0))
            s = Vector((-d.y, d.x, 0))
            l = reach*rng.uniform(.82, 1.12)
            card((0, 0, z+l*.2), d*l+Vector((0, 0, -l*.05)), s*l*1.15, 'fir', needle, .38, lit=(d.x*.75, d.y*.75, .75))
    for k in range(3):
        a = math.pi*k/3
        s = Vector((math.cos(a), math.sin(a), 0))
        card((0, 0, h*.74), (0, 0, h*.28), s*r*.7, 'fir', needle, 0, lit=(-s.y*.4, s.x*.4, 1))


def root():
    """What a clump stands on, under the ground: every model has a solid, and nobody trips over this one."""
    solid(0, 0, -.3, .4, .4, .2)


bark = fk.paint('Fir bark', '5d4a3d', .95, tex='concrete', span=2)


@piece('A tall dark fir', 1600)
def fir_a(): fir(19, 4.4, 17)


@piece('A slender fir', 1300)
def fir_b(): fir(14, 3.2, 15)


@piece('A young fir', 700)
def fir_c(): fir(7.5, 2.4, 10, bare=.05)


@piece('A broad garden tree', 1600)
def maple():
    for k, (a, l, z) in enumerate(((20, 2.6, 5.2), (140, 2.9, 5.6), (265, 2.4, 5.0), (80, 1.2, 6.8))):
        d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        sk.tube([(0, 0, 2.1), tuple(d*l*.45+Vector((0, 0, z*.72))), tuple(d*l+Vector((0, 0, z)))], .11, bark, 5, smooth=True)
    lathe(0, 0, [(.36, -.5), (.24, .4), (.2, 2.4)], bark, 8)
    solid(0, 0, 1.2, .42, .42, 3.4)
    for k in range(64):
        a, u = 2.39996*k, 1-2*(k+.5)/64
        rr = math.sqrt(1-u*u)
        n = Vector((rr*math.cos(a), rr*math.sin(a), u))
        c = Vector((n.x*3.1, n.y*3.1, 6.1+n.z*2.1))*1.
        if u < -.75:
            continue
        t = n.orthogonal().normalized()
        t = (Matrix.Rotation(rng.uniform(0, 6.28), 3, n) @ t)
        w = n.cross(t)
        size = rng.uniform(2.1, 2.8)
        lean = n*rng.uniform(-.5, .5)*size*.5
        card(c-t*size/2-lean*.5, t*size+lean, w*size, 'bough', sprig, lit=(n.x, n.y, n.z*.6+.7))


@piece('A clump of shrubs', 500)
def shrub():
    root()
    for x, y, r in ((0, 0, .95), (.95, .35, .7), (-.75, .5, .75), (.2, -.8, .6)):
        tuft(x, y, 0, r)


@piece('Ferns by a path', 260)
def fern():
    root()
    for i in range(6):
        a = math.tau*i/6
        plant(.75*math.cos(a)*(i > 0), .75*math.sin(a)*(i > 0), -.03, rng.uniform(.34, .5), 'fern', 3)


@piece('A drift of violet lupins', 260)
def lupin():
    root()
    for i in range(7):
        a = math.tau*i/6
        plant(.7*math.cos(a)*(i > 0), .7*math.sin(a)*(i > 0), -.03, rng.uniform(.36, .46), 'lupin', 2, rng.uniform(.8, 1.15))


@piece('Reeds', 260)
def reed():
    root()
    for i in range(7):
        a = math.tau*i/6
        plant(.7*math.cos(a)*(i > 0), .7*math.sin(a)*(i > 0), -.1, rng.uniform(.4, .5), 'reed', 2, rng.uniform(1.5, 2.1))
