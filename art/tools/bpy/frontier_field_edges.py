"""Where the aprons of the field kit end (art/tools/sites/edges.mjs): a broken lip of concrete, and spoil that runs
from it down to the ground, which may lie half a metre lower. struct.common.deck_edge*, plain, _snow and _red after
the ground of the crossing.

Blender 4.5 -b --python art/tools/bpy/frontier_field_edges.py -- [piece ...]      (all, or those named)
"""
import math
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_kit as fk
from frontier_kit import box, face, fine, paint, solid
from frontier_curve import card

fk.kit('common')
fk.SOURCE = 'frontier_field_edges.py'
concrete = paint('Field concrete', 'aaa496', tex='concrete')
rust = paint('Rusted bar', '7a4a30', .85)
#            spoil, stones, what grows in it
GROUND = {'': (paint('Spoil', 'a89c80', .95, tex='gravel'), ('9a917d', '7d776b'), 'd9b75c'),
          '_snow': (paint('Trodden snow', 'dfe6ea', .9, tex='tarmac', span=3), ('eef2f5', '8b8d8f'), None),
          '_red': (paint('Red spoil', 'a85c38', .95, tex='gravel'), ('a2614a', '83796f'), 'd98a42')}


def edge(w, seed, kind):
    spoil, stones, grass = GROUND[kind]
    stones = [paint(f'Spoil stone {c}', c, .9, tex='concrete') for c in stones]
    grass = grass and paint(f'Dry sprigs {grass}', grass, .85, tex='sprigs', span=1, card=True)
    rng = random.Random(seed)
    n = round(w/.75)
    x = [-w/2+w*i/n for i in range(n+1)]
    # a tide line of spoil: near the slab it is level with it, then it falls away under the ground
    out = [1.5+.35*math.sin(1.3*a+seed)+rng.uniform(-.25, .25) if 0 < i < n else 1.45 for i, a in enumerate(x)]
    rows = [lambda i: (x[i], -.1, .05), lambda i: (x[i], out[i], -.015), lambda i: (x[i], out[i]+.9, -.28), lambda i: (x[i], out[i]+1.5, -.62)]
    for i in range(n):
        for a, b in zip(rows, rows[1:]):
            face([a(i), a(i+1), b(i+1), b(i)], spoil, (0, .3, 1))
    # the lip: what broke off the slab, lying where it fell
    at = -w/2+.3
    while at < w/2-.5:
        a = rng.uniform(.35, 1.1)
        if rng.random() < .62:
            box(at+a/2, rng.uniform(.1, .4), rng.uniform(-.03, .015), a, rng.uniform(.3, .7), .1, concrete, rng.uniform(-14, 14), rng.uniform(-6, 2), bevel=.02)
        at += a+rng.uniform(.1, .8)
    with fine():
        for _ in range(round(w*2.6)):
            i, y = rng.uniform(-w/2+.3, w/2-.3), rng.uniform(.3, 1.9)
            a = rng.uniform(.07, .24)
            box(i, y, .03-.035*y+a*.1, a*rng.uniform(1, 1.7), a, a*.6, rng.choice(stones+[concrete]), rng.uniform(0, 180), rng.uniform(-9, 9), bevel=.02)
        for k in range(round(w/6)):
            i = -w/2+6*k+rng.uniform(1, 5)
            box(i, .35, .06, .02, .8, .02, rust, rng.uniform(-30, 30), rng.uniform(4, 12))
    for _ in range(round(w*.55) if grass else 0):
        h, i, y = rng.uniform(.22, .5), rng.uniform(-w/2+.4, w/2-.4), rng.uniform(.5, 1.9)
        for k in range(2):
            a = math.pi*(k+rng.uniform(-.2, .2))/2
            card((i, y, -.06), (.15*h*math.cos(a+1.57), .15*h*math.sin(a+1.57), h), (h*math.cos(a), h*math.sin(a), 0), 'reed', grass, .1)
    solid(0, .8, -.16, w, 1.8, .3)


SIZES = {'deck_edge': (12, 611), 'deck_edgelong': (24, 612), 'deck_edgehalf': (6, 613)}
if __name__ == '__main__':
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for name in want or [a+b for a in SIZES for b in GROUND]:
        plain = name.removesuffix('_snow').removesuffix('_red')
        w, seed = SIZES[plain]
        edge(w, seed, name[len(plain):])
        fk.export(name, f'Edge of an apron, {w} metres: a broken lip, spoil and stones'+{'': '', '_snow': ', in snow', '_red': ', red earth'}[name[len(plain):]])
    fk.done()
