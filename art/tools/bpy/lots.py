"""The sealed lots of the freight between the worlds (docs/INTERPLANETARY.md): struct.freight.lot.<class>, a pallet with
six transit crates, and struct.freight.heavy, one heavy piece under its cover. With the paints of the freighters.

    blender -b --python art/tools/bpy/lots.py -- [ammo armor weapon heavy] [--look folder]

One unit is one metre, z 0 the floor, the origin in the middle; a pallet's long side lies along X, a heavy piece's along
Y (the game's Z). A lot of fewer than six hides the crates from part.crate.6 down: 4 to 6 stand on 1 to 3.
What a lot is one reads three times: from the colour of its seal, from the shape of its crates, from their mark.
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import freighters as fr
from freighters import (Vector, bar, box, chrome, dark, face, fine, graphite, paint, part, prism, shape, sides, white, yellow)

hull = paint('Transit crate', 'a9aca8', .55, .1)
lid = paint('Transit lid', '646a6e', .5, .2)
foot = paint('Pallet steel', '83878a', .5, .4)
cloth = paint('Cargo cover', '8d8c70', tex='cloth', span=6, bump=.45)
tag = paint('Lot tag', 'e9e2d2', .7)
SEAL = {'ammo': paint('Seal ammo', 'd9a441', .5), 'armor': paint('Seal armor', '4f86d8', .5), 'weapon': paint('Seal weapon', 'c4473a', .5)}
BASE, TOP = .18, 1.46           # the pallet's deck; the most a lot may be high is 1.5


def pallet():
    """2.4 by 1.1 m, open for forks from both sides."""
    box(0, 0, BASE-.02, 2.4, 1.1, .04, foot)
    for x in (-1.08, 0, 1.08):
        box(x, 0, .075, .2, 1.1, .15, foot)
    with fine():
        for y in sides:
            box(0, y*.52, BASE-.045, 2.4, .06, .09, foot)
            for x in (-.54, .54):
                box(x, y*.552, BASE-.045, .5, .005, .06, yellow)


def mark(kind, at, u, v, n, size):
    """The class as a mark, dark on a white tag: three rounds, a shield, a long arm. u to the right, v up, n outwards."""
    p = lambda a, b, k: at+u*a*size+v*b*size+n*k
    plate = lambda pts, c, k: face([p(a, b, k) for a, b in pts], c, n)
    plate([(-.5, -.42), (.5, -.42), (.5, .42), (-.5, .42)], tag, .004)
    if kind == 'ammo':
        for x in (-.28, 0, .28):
            plate([(x-.09, -.3), (x+.09, -.3), (x+.09, .1), (x, .32), (x-.09, .1)], dark, .008)
    elif kind == 'armor':
        plate([(-.28, .3), (-.28, -.05), (0, -.33), (.28, -.05), (.28, .3)], dark, .008)
    else:
        plate([(-.42, .02), (.42, .02), (.42, .14), (-.42, .14)], dark, .008)
        plate([(-.42, -.16), (-.26, -.16), (-.12, .02), (-.42, .02)], dark, .008)
        plate([(.0, -.26), (.12, -.26), (.12, .02), (.0, .02)], dark, .008)


def crate(kind, x, y, z):
    """One sealed crate, its middle at x y, standing on z."""
    seal, FAR = SEAL[kind], fr.FAR
    X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    if kind == 'weapon':                                       # long, narrow, on its edge, a handle on top
        w, d, h = 2.28, .33, .52
        box(x, y, z+h*.4, w, d, h*.8-.02, hull, bevel=0 if FAR else .018)
        box(x, y, z+h*.76, w+.02, d+.02, .07, seal)
        box(x, y, z+h*.88, w-.02, d-.02, h*.2, lid, bevel=0 if FAR else .018)
        for k in sides:
            box(x+k*(w/2-.032), y, z+h*.46, .1, d+.024, h*.86, lid)
        with fine():
            for k in (-.35, .35):
                box(x+k, y, z+h-.005, .24, .04, .03, dark)
            for k in sides:
                mark(kind, Vector((x-.62, y+k*d/2, z+h*.36)), X*-k, Z, Y*k, .3)
                for a in (.1, .75):
                    box(x+a, y+k*(d/2+.012), z+h*.72, .1, .024, .16, chrome)
            mark(kind, Vector((x-.7, y, z+h*.98)), X, Y, Z, .26)
        return
    w, d, h = .75, 1.02, .625
    if kind == 'ammo':                                         # a cube on four posts, two ridges on its lid
        box(x, y, z+.24, w-.05, d-.05, .44, hull, bevel=0 if FAR else .015)
        box(x, y, z+.465, w-.02, d-.02, .06, seal)
        box(x, y, z+.535, w-.03, d-.03, .1, lid)
        with fine():
            for a in sides:
                box(x+a*.2, y, z+.6, .16, d-.12, .045, lid)
                for b in sides:
                    box(x+a*(w/2-.045), y+b*(d/2-.045), z+.3, .085, .085, .6, lid)
        side, top = d/2-.025, z+.585
    else:                                                      # eight-sided, a chest with sloping shoulders
        c = .15
        out = [(-d/2+c, 0), (d/2-c, 0), (d/2, c), (d/2, h-c), (d/2-c, h), (-d/2+c, h), (-d/2, h-c), (-d/2, c)]
        n, W = 8, w-.02
        shape([(x+e*W/2, y+a, z+b) for e in sides for a, b in out],
              [tuple(range(n)), tuple(range(n, 2*n))]+[(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)], hull)
        grow = lambda s, e0, e1, col: shape([(x+e, y+a*s, z+h/2+(b-h/2)*s) for e in (e0, e1) for a, b in out],
                                            [tuple(range(n)), tuple(range(n, 2*n))]+[(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)], col)
        for e in () if FAR else sides:
            grow(1.012, *sorted((e*.37, e*.28)), lid)
        if FAR:
            grow(1.02, -.05, .05, seal)
        else:
            grow(1.02, -.17, -.09, seal)
            grow(1.02, .09, .17, seal)
        side, top = d/2, z+h
    with fine():
        for k in sides:
            at = Vector((x, y+k*side, z+(.24 if kind == 'ammo' else h/2)))
            mark(kind, at+Y*k*(.012 if kind == 'armor' else 0), X*-k, Z, Y*k, .36 if kind == 'ammo' else .3)
            if kind == 'ammo':
                for a in sides:
                    box(x+a*.2, y+k*(d/2-.004), z+.46, .09, .03, .15, chrome)
        if kind == 'armor':
            mark(kind, Vector((x, y, top+.012)), X, Y, Z, .34)
        else:
            mark(kind, Vector((x, y, top)), Y, X*-1, Z, .22)


def lot(kind):
    def draw():
        pallet()
        for n in range(6):
            k, up = n % 3, n//3
            if kind == 'weapon':
                x, y, z = 0, (k-1)*.355, BASE+up*.53
            else:
                x, y, z = (k-1)*.785, 0, BASE+up*.64
            with part(f'crate.{n+1}', (x, y, z)):
                crate(kind, x, y, z)
    return draw


def heavy():
    """A tracked machine under a strapped cover, on its own two skids: 4.4 by 12 m, 2.8 m high."""
    FAR = fr.FAR
    for s in sides:
        box(s*1.35, 0, .16, .5, 11.8, .32, graphite, bevel=0 if FAR else .04)
        for i in range(0 if FAR else 7):                       # its rollers, under the hem
            fr.lathe_x(s, 1.62, (i-3)*1.45, .74, [(.42, 0), (.42, .3)], dark, 8)
        box(s*1.75, 0, .72, .24, 10.6 if FAR else 10.3, .5, graphite)
    for y in (-4.8, -1.6, 1.6, 4.8):
        box(0, y, .2, 4.1, .35, .22, yellow)
    # The cover: over a hull, a turret and a long barrel ahead of it, hanging between its straps.
    ys = [-5.95, -5.7, -4.6, -3.2, -2.3, -1.4, -.4, .8, 1.5, 2.6, 3.8, 5.0, 5.75, 5.95]
    crown = [1.35, 1.7, 1.85, 1.95, 2.55, 2.72, 2.72, 2.6, 2.05, 1.98, 1.95, 1.85, 1.62, 1.3]
    if FAR:
        ys, crown = ys[::2]+ys[-1:], crown[::2]+crown[-1:]
    m = 6 if FAR else 12

    def at(i, k, grow=0.):
        t = 2*k/m-1
        top, end = crown[i], abs(ys[i]) > 5.6
        w = 2.12-(.12 if end else 0)+(0 if FAR else .035*math.sin(i*2.1+k*.4))
        f = abs(t)
        if f < .62:                                            # over the top, with the turret's lump
            x, z = t/.62*(1.55 if top < 2.2 else 1.2), top-.16*(f/.62)**2-(0 if FAR else .03*math.sin(k*2.3+i))
        else:
            g = (f-.62)/.38
            x = math.copysign((1.55 if top < 2.2 else 1.2)+(w-(1.55 if top < 2.2 else 1.2))*min(1, g*1.5), t)
            z = (top-.16)*(1-g)+.62*g+(.05*math.sin(i*1.9) if g > .99 and not FAR else 0)
        return Vector((x*(1+grow/2.2), ys[i], z+grow))
    mid = Vector((0, 0, 1))
    for i in range(len(ys)-1):
        for k in range(m):
            q = [at(i, k), at(i+1, k), at(i+1, k+1), at(i, k+1)]
            f = face(q, cloth, sum(q, Vector())/4-mid*Vector((0, 0, 1)).z-Vector((0, ys[i], 0)))
            f.smooth = not FAR
    for i, d in ((0, -1), (len(ys)-1, 1)):
        face([at(i, k) for k in range(m+1)], cloth, (0, d, 0))
    if FAR:
        for i in (1, 5):
            for k in range(m):
                a, b = at(i, k, .05), at(i, k+1, .05)
                face([a-Vector((0, .1, 0)), a+Vector((0, .1, 0)), b+Vector((0, .1, 0)), b-Vector((0, .1, 0))], yellow, (a+b)/2-Vector((0, ys[i], 1)))
        return
    for i in (2, 3, 8, 10):                                    # straps, down to the yellow beams
        for k in range(m):
            a, b, e = at(i, k, .035), at(i, k+1, .035), Vector((0, .06, 0))
            face([a-e, a+e, b+e, b-e], yellow, (a+b)/2-Vector((0, ys[i], 1)))
        for s in sides:
            p = at(i, m if s > 0 else 0, .035)
            bar(p-Vector((s*.03, 0, 0)), (s*2.0, ys[i], .24), .03, yellow, 5)
            box(p.x-s*.035, p.y, p.z-.08, .08, .16, .2, chrome)
    for s in sides:                                            # its tags, a red seal over each strap's end
        p = Vector((s*2.14, 4.4 if s > 0 else -4.0, 1.12))
        box(*p, .05, 1.1, .62, tag)
        box(p.x+s*.03, p.y, p.z+.2, .02, .9, .12, SEAL['weapon'])
        for a in (-.06, -.18):
            box(p.x+s*.03, p.y-.1, p.z+a, .02, .7, .05, dark)
        for y in sides:
            bar((s*1.35, y*5.85, .2), (s*1.35, y*5.99, .2), .1, yellow, 8)


THINGS = {
    **{k: (lot(k), f'struct.freight.lot.{k}', f'freight_lot_{k}',
           f'A lot of {word}, 2.4 x 1.1 m along X: a pallet with six sealed transit crates, two high ({look}). Nodes part.crate.1 to 6, '
           f'the lower three first: hide the missing ones from 6 down')
       for k, word, look in (('ammo', 'ammunition', 'cubes on posts, amber seals, three rounds'),
                             ('armor', 'armour', 'eight-sided chests, blue seals, a shield'),
                             ('weapon', 'weapons', 'long cases on edge, red seals, a long arm'))},
    'heavy': (heavy, 'struct.freight.heavy', 'freight_heavy',
              'A heavy piece as freight, 4.4 x 12 m along Z, 2.8 m high: a tracked machine under a strapped cover on its own skids. It stands at 0.75 m on struct.home.cradle'),
}
VIEWS = [('1', (2.6, 3.2, 2.4), (0, 0, .7), 40, False), ('2', (-1.0, -4.2, 1.7), (0, 0, .7), 40, False)]
FARTHER = [('1', (9, 10, 6), (0, 0, 1.2), 48, False), ('2', (-12, -4, 3), (0, 0, 1.2), 48, False)]

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    look = args[args.index('--look')+1] if '--look' in args else None
    for key in [a for a in args if a in THINGS] or list(THINGS):
        draw, name, file, text = THINGS[key]
        fr.write(draw, name, 'structs/'+file, text, look=look, views=FARTHER if key == 'heavy' else VIEWS, source='lots.py')
    fr.fk.done()
