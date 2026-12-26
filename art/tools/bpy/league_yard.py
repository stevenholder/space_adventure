"""Trestle Yard, the launch yard of Hearthfall: the plan of Outer Quay (compact_quay.py) in the Kiln League's make. Floors,
rooms, beds and moving parts are the same, so that what the game does in one it does in the other. struct.league.yard_<piece>.

Blender 4.5 -b --python art/tools/bpy/league_yard.py -- [piece ...]      (all, or those named)
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_compact as fc
import frontier_league as fl
import frontier_kit as fk
from frontier_league import beam, chimney, girder, ribs, saw, twin

# What the plan is made of here, before compact_quay takes it over.
fc.stone, fc.grit, fc.ivory, fc.lining = fl.conc, fl.conc, fl.cream, fl.pale
fc.deck, fc.flags, fc.indoor, fc.tar = fl.slabs, fl.slabs, fl.slabs, fl.tar
fc.blue, fc.steel, fc.dark, fc.shut, fc.grate = fl.iron, fl.dark, fl.ink, fl.rib, fl.tread
fc.ochre, fc.white, fc.wood, fc.lit = fl.ochre, fl.bone, fl.wood, fl.lit
fk.FRAME.update(color=fl.dark, glow=fl.lamp)
MADE = {'Coastguard cobalt': fl.iron, 'Ivory plate': fl.cream, 'Ivory lining': fl.pale, 'Harbour concrete': fl.conc, 'Harbour steel': fl.dark,
        'Rescue ochre': fl.ochre, 'Dark recess': fl.ink}
for f in vars(fc).values():                         # and what its furniture is made of unless told
    if getattr(f, '__defaults__', None):
        f.__defaults__ = tuple(MADE.get(v, v) if isinstance(v, str) else v for v in f.__defaults__)
import compact_quay as q
from compact_quay import D, EAVE, F, N, P, RIBS, T, W, WALK, bay, block, box, door, face, fine, sides, solid, window

fk.kit('league')
fk.SOURCE = 'league_yard.py'
q.NAMES.update(yard='TRESTLE YARD', desk='WEIGH TICKET', first='PRESS HALL')
q.FRONT = 17.6, 1.
q.ROAD_END, q.ROAD_JOIN = 20.4, 226.
HIGH = 18.2         # the nave's walls end, its sawtooth begins


def chevrons(x, y, z, w, h, turn, n=5):
    """A cream board with red slashes over a way in. (x, y) is on the wall."""
    r = fk._turned(turn)
    o, u = r @ fk.Vector((0, .12, 0)), r @ fk.Vector((-1, 0, 0))
    box(x+o.x, y+o.y, z, w, .24, h, fl.cream, turn, bevel=.03)
    n_ = r @ fk.Vector((0, 1, 0))
    c = fk.Vector((x, y, z))+n_*.255
    with fine():
        for i in range(n):
            a = -w/2+w*(i+.12)/n
            b = a+w/n*.42
            s = h*.45
            up = fk.Vector((0, 0, 1))
            face([c+u*a-up*s, c+u*b-up*s, c+u*min(b+s, w/2-.03)+up*s, c+u*min(a+s, w/2-.03)+up*s], fl.iron, n_)


def shell():
    """Red frames, a sawtooth over the nave and a lower one over each wing."""
    for y in RIBS:
        end = abs(y) > 17
        for s in sides:
            if not end:
                block(s*(N-.35), y, -1.4, HIGH-.3, .8, .9, fl.iron, bevel=.04)
                box(s*(N-.35), y, .75, 1.0, 1.1, 1.4, fl.conc, bevel=.05)
                with fine():
                    for k in range(6):
                        box(s*(N-.35), y, 2.6+k*2.6, .9, 1.0, .16, fl.rust)
                twin((s*(N-.8), y, 14.6), (s*(N-4.6), y, HIGH-.5), .8, .3, .3)
        if not end:
            girder((-N+.4, y, HIGH-.1), (N-.4, y, HIGH-.1), 1.3, 8, .3, fl.dark)
    saw(-N-.2, N+.2, -D+.1, D-.1, HIGH, 3, up=3.4, hang=.6, seam=6)
    for s in sides:
        x = s*N
        # the wall over the wing's roof: glass between red posts
        a, b = ((x, -D+.4), (x, D-.4)) if s > 0 else ((x, D-.4), (x, -D+.4))
        fk.wall(a, b, EAVE, HIGH-EAVE, fl.red, fl.pale, [window(p, 5.4, 2.6, 4.4, pane=fl.lit, bars=5) for p in (-13.4, -6.7, 0, 6.7, 13.4)], .4)
        box(x, 0, EAVE-.1, .6, 2*D-.8, .5, fl.dark, hard=True)
        x0, x1 = sorted((s*(N+.25), s*(W+.3)))
        saw(x0, x1, -D+.1, D-.1, EAVE, 4, up=2.3, hang=.5, seam=6)
        for y in RIBS[1:-1]:
            girder((s*(N+.5), y, EAVE-.15), (s*(W-.5), y, EAVE-.15), .9, 7, .26, fl.dark)
        box(s*(W+.25), 0, EAVE-.12, .4, 2*D+1, .55, fl.iron, bevel=.05)


def gable(y, out, mouth):
    """An end wall of the nave, straight up to its sawtooth."""
    hole = [dict(at=0, w=2*mouth[0], lo=mouth[1], hi=mouth[2], frame=False, pane=None)] if mouth else [
        window(x, 4.4, 2.6, 14.6, pane=fl.lit, bars=4) for x in (-6.2, 0, 6.2)]
    a, b = ((N, y), (-N, y)) if out > 0 else ((-N, y), (N, y))
    fk.wall(a, b, 0, HIGH, fl.red, fl.pale, hole, .4)
    solid(0, y, -.7, 2*N, .4, 1.4)
    box(0, y+out*.06, -.1, 2*N, .5, 2.4, fl.conc)
    for s in sides:
        beam((s*N, y+out*.3, -1.4), (s*N, y+out*.3, HIGH+.4), 1.1, .9, fl.iron)
        if mouth:
            beam((s*(mouth[0]+.45), y+out*.35, 0), (s*(mouth[0]+.45), y+out*.35, mouth[2]+.6), .7, .6, fl.dark)
    if mouth:
        chevrons(0, y+out*.2, mouth[2]+.45, 2*mouth[0]+1.6, .7, 0, 11)
    else:
        ribs((-N, y-.2), (N, y-.2), 1.2, 10.6, 3.6)
        for s in sides:
            twin((s*1.4, y-.42, 10.6), (s*9.8, y-.42, 1.4), 1.1, .32, .32)


def wings():
    """The outer walls: ribbed red sheet on a concrete foot, twin diagonals between the frames."""
    m = (W+N)/2
    for s in sides:
        a, b = sorted((s*N, s*W))
        fk.wall((a, -D+.2), (b, -D+.2), 0, EAVE, fl.rib, fl.pale,
                [bay(s*(28-m), 8, 5.4, shutter=fl.rib), window(s*(15.4-m), 4, 1.6, 6.6, pane=fl.lit, bars=3)], .4)
        fk.wall((b, D-.2), (a, D-.2), 0, EAVE, fl.rib, fl.pale,
                [dict(door(-s*(WALK-m), 2.4, 2.8), lo=T, hi=T+2.8), window(-s*(24.2-m), 5, 1.5, T+1.1, pane=fl.lit, bars=4), window(-s*(31.4-m), 5, 1.5, T+1.1, pane=fl.lit, bars=4)], .4)
        side = [door(s*14.6, 2.0, leaf=fl.iron)]+[window(s*o, 4, 1.5, T+1.1, pane=fl.lit, bars=3) for o in (-13.6, -6.4, .8, 7.6)]
        fk.wall((s*(W-.2), -s*(D-.4)), (s*(W-.2), s*(D-.4)), 0, EAVE, fl.rib, fl.pale, side, .4)
        for y in RIBS:
            beam((s*(W+.2), y, -1.4), (s*(W+.2), y, EAVE+.2), .7, .8, fl.iron)
            solid(s*(W+.2), y, (EAVE-1.4)/2, .8, .7, EAVE+1.4)
        for y0, y1 in zip(RIBS, RIBS[1:]):
            if y1 < 12:
                twin((s*(W+.28), y0+.7, .9), (s*(W+.28), y1-.7, 6.4), .9, .3, .3)
        for x, y, turn in [(x, -D, 180) for x in (12.6, 20.6, 35.4)]+[(x, D, 0) for x in (12.2, 20.6, 27.4, 35.4)]:
            o = math.copysign(.2, y)
            beam((s*x, y+o, -1.4), (s*x, y+o, EAVE+.2), .7, .8, fl.iron)
            solid(s*x, y+o, (EAVE-1.4)/2, .7, .8, EAVE+1.4)

        for x0, x1 in ((N, 23.4), (32.6, W)):           # the foot, open where the carts go in
            box(s*(x0+x1)/2, -D+.18, -.1, x1-x0, .54, 2.2, fl.conc)
        box(s*m, D-.18, -.2, W-N, .54, 2.4, fl.conc)
        for y0, y1 in ((-D+.1, 13.3), (15.9, D-.1)):
            box(s*(W-.18), (y0+y1)/2, -.1, .54, y1-y0, 2.2, fl.conc)
        for k in sides:
            block(s*28+k*4.5, -D-.5, -1.4, 1.1, .4, .4, fl.ochre)
            beam((s*28+k*4.6, -D-.5, 0), (s*28+k*4.6, -D-.5, 5.8), .5, .5, fl.dark)
        q.lintel(s*28, -D, 5.75, 10, 180, 1.3, 1.4)
        chevrons(s*28, -D-.02, 7.75, 10, .8, 180, 9)
        q.lintel(s*W, 14.6, 3, 3, 90*s, .6, 1.2)
        box(s*(WALK+2.4), D-.5, T+1.4, 2.3, .1, 2.76, fl.iron)     # its leaf, open
        q.lintel(s*WALK, D, T+3.1, 3.6, 0, .6, 1.2)
        fk.ramp(s*28, -D-3.6, -.46, F, 0, 9.4, 3.65, fl.tar, fl.conc, deep=1.0)
        fk.ramp(s*(W+2.9), 14.6, -.66, F, -90*s, 2.4, 2.95, fl.slabs, fl.conc, deep=1.0)


def legs():
    """The trestle: red towers with twin diagonals under the girders."""
    rows, xs = (34, 46, 58, 70, 82, 95), (-30, -18, -6, 6, 18, 30)
    for x in xs:
        girder((x, 31, P-1.0), (x, 99, P-1.0), 1.5, 17, .4, webs=(1,))
        solid(x, 65, P-1.8, .5, 68, 1.9)
        for y in rows:
            foot = -14
            beam((x, y, foot), (x, y, P-1.2), .8, .8, fl.iron)
            solid(x, y, (foot+P-1.2)/2, .8, .8, P-1.2-foot)
            fk.tier(x, y, foot, -6.4, 2.6, 2.6, 1.6, 1.6, fl.conc)
        for i, (a, b) in enumerate(zip(rows, rows[1:])):
            with fine():
                twin((x, a+.3, -7), (x, b-.3, P-2.8), .8, .28, .28) if i % 2 else twin((x, b-.3, -7), (x, a+.3, P-2.8), .8, .28, .28)
    for y in rows:
        beam((-34.6, y, P-1.1), (34.6, y, P-1.1), .5, .6, fl.dark)
        for a, b in zip(xs, xs[1:]):
            with fine():
                beam((a+.3, y, -5), (b-.3, y, P-2.6), .3, .3, fl.iron)


q.shell, q.gable, q.wings, q.legs = shell, gable, wings, legs


@q.piece('Three stacks of the dispatch hall of Trestle Yard on one breeching, and the dust house under them; its origin is the hall\'s')
def quay_stacks():
    # beside the pad, on the OUT side, where nothing flies
    block(-25.2, 23.6, -1.6, 2.6, 8.2, 3.6, fl.soot)
    box(-25.2, 23.6, 2.75, 8.6, 4.0, .3, fl.iron)
    for i in range(3):
        chimney(-28+2.8*i, 23.6, 2.8, 25+2*i, 1.05, bands=5)
    with fine():
        for i in range(4):
            box(-28.2+2*i, 25.45, 1.3, 1.2, .1, 1.6, fl.ember if i % 2 else fl.ink)


@q.piece('Hand cart with cases')
def quay_cart():
    fc.cart()


@q.piece('Hauler at rest: a cream cab, eight wheels, cases on its bed')
def quay_truck():
    fc.truck()


if __name__ == '__main__':
    q.main('yard_', lambda t: t.replace('Outer Quay', 'Trestle Yard').replace('Lantern Reach', 'Hearthfall').replace('marine piles', 'a red trestle')
           .replace('over the shore', 'over the rim of the pit').replace('Storm door', 'Dust shutter').replace('Coil House', 'Press Hall'))
