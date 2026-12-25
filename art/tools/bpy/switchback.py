"""The utility shuttle and its makers (ship.shuttle*, docs/SHUTTLE.md "The model").

    LD_LIBRARY_PATH=/usr/lib/wsl/lib blender -b --factory-startup --python-exit-code 1 \
        --python art/tools/bpy/switchback.py -- --maker rivet [--draft] [--blend /absolute/Shuttle.blend]

--maker is default (nobody's: ship.shuttle), switchback, rivet or lumen. All four share the frame:
hull, cabin plan, ramp, gear, pivots and clips. A part a maker shapes for itself is a function
with the maker's name behind it (`nose_rivet`); `part('nose')` finds it, or Switchback's.

Everything here is written in the vehicle's frame, in metres: +X to the left of who looks
ahead, +Y up, +Z ahead, origin on the ground. `side()` mirrors what is built inside it.

One mesh is built for the outside and one for the cabin. Each is unwrapped into an atlas,
baked (paint, wear, contact shade; the cabin also gets the light of its own lamps) and only
then cut into the nodes the client moves. --draft skips the bake and paints flat colours.
"""
import math
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from craft import *  # noqa: E402,F403  (empties the scene)

KEY = 'shuttle' if MAKER == 'default' else 'shuttle_' + MAKER


def part(name):
    return globals().get(name + '_' + MAKER) or globals()[name]


# ---- the hull's lines -----------------------------------------------------------------------
BELLY, CHINE, SHOULDER, ROOF = (2.0, .85), (2.75, 1.5), (2.75, 3.75), (1.9, 4.75)
FORE = 2.3          # the main section begins here and runs aft
AFT = -7.86
FLOOR = 1.4


def side_x(z):
    pts = [(FORE, 2.75), (6.3, 2.3), (7.55, 1.86), (7.96, 1.4)]
    if z <= FORE:
        return 2.75
    for (a, x), (b, y) in zip(pts, pts[1:]):
        if z <= b:
            return x + (y - x) * (z - a) / (b - a)
    return pts[-1][1]


def flank(z, y):
    return V((side_x(z), y, z))


def slope(z, k):
    """The chamfer between shoulder and roof, k from 0 to 1."""
    return V((SHOULDER[0] + (ROOF[0] - SHOULDER[0]) * k, SHOULDER[1] + (ROOF[1] - SHOULDER[1]) * k, z))


SLOPE = V((1, .85, 0)).normalized()
# Greenhouse corners. Q lies in the plane of the other three, so the side window is flat.
WF, WB, WR = V((2.04, 2.42, 6.15)), V((2.68, 2.46, 2.95)), V((1.44, 4.1, 4.5))
_n = (WB - WF).cross(WR - WF)
WQ = V((0, 4.36, 2.95))
WQ.x = WF.x - (_n.y * (WQ.y - WF.y) + _n.z * (WQ.z - WF.z)) / _n.x
SIDEWAYS = _n.normalized() if _n.x > 0 else -_n.normalized()
AHEAD = (V((1, 0, 0)).cross(WR - V((WR.x, WF.y, WF.z)))).normalized()
AHEAD = AHEAD if AHEAD.z > 0 else -AHEAD


def pane(z, y):
    """A point of the greenhouse's side plane."""
    return V((WF.x - (_n.y * (y - WF.y) + _n.z * (z - WF.z)) / _n.x, y, z))


# ---- outside --------------------------------------------------------------------------------
WELLS = [(3.22, 5.66), (-6.86, -4.42)]      # where the legs fold away, z
LEGS = [4.1, -5.3]
WELL_TOP = 1.3


def hull_shell():
    with side():
        # Main section: flank, chamfer, half the roof.
        quad((*CHINE, FORE), (*SHOULDER, FORE), (*SHOULDER, AFT), (*CHINE, AFT), graphite, (1, 0, 0))
        quad((*SHOULDER, FORE), (*ROOF, FORE), (*ROOF, AFT), (*SHOULDER, AFT), graphite, SLOPE)
        quad((0, ROOF[1], FORE), (*ROOF, FORE), (*ROOF, AFT), (0, ROOF[1], AFT), coal, (0, 1, 0))
        # Lower tub ahead of it.
        tub = [(FORE, 2.0, .85, 1.5, 2.46), (6.3, 1.75, .9, 1.35, 2.3), (7.55, 1.3, .98, 1.28, 2.1), (7.96, 1.05, 1.08, 1.32, 1.95)]
        if MAKER == 'lumen':
            tub = tub[:2]       # its muzzle is a shell of its own
        for (z0, b0, y0, c0, t0), (z1, b1, y1, c1, t1) in zip(tub, tub[1:]):
            x0, x1 = side_x(z0), side_x(z1)
            quad((x0, c0, z0), (x0, t0, z0), (x1, t1, z1), (x1, c1, z1), graphite, (1, 0, .2))
            if z0 > 6:
                quad((b0, y0, z0), (x0, c0, z0), (x1, c1, z1), (b1, y1, z1), graphite, (1, -1, 0))
                quad((0, y0, z0), (b0, y0, z0), (b1, y1, z1), (0, y1, z1), graphite, (0, -1, 0))
                quad((0, t0, z0), (x0, t0, z0), (x1, t1, z1), (0, t1, z1), graphite, (0, 1, 0))
        z, b, y, c, t = tub[-1]
        add([V((0, y, z)), V((b, y, z)), V((side_x(z), c, z)), V((side_x(z), t, z)), V((0, t, z))], [(0, 1, 2, 3, 4)], graphite)
        # Belly and lower chamfer, with the wells left out.
        spans = [(6.3, WELLS[0][1]), (WELLS[0][0], FORE), (FORE, WELLS[1][1]), (WELLS[1][0], AFT)]

        def low(z):
            k = max(0, (z - FORE) / (6.3 - FORE))
            return V((2.0 - .25 * k, .85 + .05 * k, z)), V((side_x(z), 1.5 - .15 * k, z))
        for z0, z1 in spans:
            (b0, c0), (b1, c1) = low(z0), low(z1)
            quad(b0, c0, c1, b1, graphite, (1, -1, 0))
            quad((0, b0.y, z0), b0, b1, (0, b1.y, z1), coal, (0, -1, 0))
        for z1, z0 in WELLS:
            z0, z1 = max(z0, z1), min(z0, z1)
            for z, face in ((z0, -1), (z1, 1)):
                b, c = low(z)
                add(flat([V((0, b.y, z)), b, c, V((side_x(z), WELL_TOP + .22, z)), V((2.04, WELL_TOP + .22, z)), V((2.04, WELL_TOP, z)), V((0, WELL_TOP, z))],
                         (0, 0, face))[0], [tuple(range(7))], pitch)
            quad((0, WELL_TOP, z0), (side_x(z0), WELL_TOP, z0), (side_x(z1), WELL_TOP, z1), (0, WELL_TOP, z1), pitch, (0, -1, 0))
            # Edge of the opening under the flank.
            (_, c0), (_, c1) = low(z0), low(z1)
            quad(c0, c1, (c1.x, WELL_TOP, z1), (c0.x, WELL_TOP, z0), pitch, (1, 0, 0))
            for z, out in ((z0, 1), (z1, -1)):      # its ends, past the chamfer
                b, c = low(z)
                tri(c, (c.x, WELL_TOP, z), b.lerp(c, (WELL_TOP - b.y) / (c.y - b.y)), pitch, (0, 0, out))
            stroke([c0 + V((-.02, -.02, 0)), c1 + V((-.02, -.02, 0))], .16, coal, .07, (1, -.1, 0))
        # The greenhouse behind and beside the glass.
        if MAKER != 'lumen':        # its skin closes this step, and these would show through it
            add(flat([WB, V((*SHOULDER, FORE)), WQ], (1, .4, .4))[0], [(0, 1, 2)], coal)
            add(flat([WB, V((2.75, 2.46, FORE)), V((*SHOULDER, FORE))], (1, 0, .2))[0], [(0, 1, 2)], coal)
            add(flat([WQ, V((*SHOULDER, FORE)), V((*ROOF, FORE))], (1, 1, 1))[0], [(0, 1, 2)], coal)
        quad((0, WQ.y, WQ.z), WQ, (*ROOF, FORE), (0, ROOF[1], FORE), coal, (0, 1, .5))
        quad((0, WR.y, WR.z), WR, WQ, (0, WQ.y, WQ.z), coal, (0, 1, .2))
        # Ledge from the tub's top edge to the foot of the glass.
        e6 = V((side_x(6.3), 2.3, 6.3))
        if MAKER != 'lumen':
            quad(V((2.75, 2.46, FORE)), WB, WF, e6, cream, (.5, 1, 0))
        quad((0, WF.y, WF.z), WF, e6, (0, 2.3, 6.3), coal, (0, 1, .4))


def glazing(sign, frame):
    """Glass with a frame on the side `sign` looks to: 1 outside, -1 inside."""
    wind = [V((-WF.x, WF.y, WF.z)), WF, WR, V((-WR.x, WR.y, WR.z))]
    n = AHEAD * sign
    inner = rim(wind, .13, frame, .07, n, .015)
    rim(inner, .07, coal, .045, n, .012)
    if sign > 0:
        pts, _ = flat(wind, n)
        add(shrink(pts, n, .19), [(0, 1, 2, 3)], glass)
    with side():
        window = onto([(5.78, 2.56), (3.5, 2.56), (3.14, 3.04), (3.55, 4.03), (4.49, 4.03)], pane)
        outer = [WF, pane(3.55, WF.y + (WB.y - WF.y) * .82), WB, WQ, WR]
        around(outer, window, frame, SIDEWAYS * sign)
        rim(window, .1, coal, .05, SIDEWAYS * sign, .012)
        if sign > 0:
            pts, _ = flat(window, SIDEWAYS)
            add(shrink(pts, SIDEWAYS, .07), [tuple(range(5))], glass)


def nose():
    # Hood: bone middle, red flanks, all as heavy plates.
    def hood(x, z):
        return V((x, 2.3 - (z - 6.3) * .16 if z < 7.55 else 2.1 - (z - 7.55) * .366, z))
    plate([hood(-.62, 6.42), hood(.62, 6.42), hood(.78, 7.5), hood(-.78, 7.5)], cream, .1, (0, 1, .2), .03)
    plate([hood(-.6, 7.56), hood(.6, 7.56), hood(.52, 7.94), hood(-.52, 7.94)], cream, .08, (0, 1, .4), .025)
    cube((0, 2.33, 6.4), (1.5, .1, .2), coal, .025, turn('X', 14))
    for k in range(4):
        cube((0, 2.42 - .02 * k, 6.52 + .07 * k), (.7, .02, .035), pitch)
    with side():
        plate([hood(.68, 6.4), hood(2.2, 6.4), hood(1.78, 7.5), hood(.84, 7.5)], red, .09, (0, 1, .2), .03)
        plate([hood(.64, 7.57), hood(1.74, 7.57), hood(1.33, 7.93), hood(.56, 7.93)], redder, .07, (0, 1, .4), .025)
        # Lamps in a deep graphite bumper.
        cube((1.0, 1.52, 7.88), (.92, .74, .26), graphite, .08)
        cube((1.0, 1.5, 7.985), (.6, .36, .1), coal, .04)
        lamp([(.76, 1.38, 8.03), (1.24, 1.38, 8.03), (1.24, 1.63, 8.03), (.76, 1.63, 8.03)], amber, (0, 0, 1), steel, .025, .02)
        # The corner plate and its red cheek with the running light.
        a, b = V((side_x(7.55), 1.36, 7.55)), V((side_x(7.96), 1.4, 7.96))
        plate([a, b, V((b.x, 1.9, b.z)), V((a.x, 2.04, a.z))], graphite, .06, (1, 0, 1), .02)
        n = (flank(7.5, 1) - flank(6.4, 1)).cross(V((0, 1, 0)))
        n = n if n.x > 0 else -n
        plate(onto([(7.5, 1.36), (7.5, 2.05), (6.36, 2.24), (6.36, 1.4)], flank), red, .07, n, .025)
        lamp(onto([(7.32, 1.68), (7.38, 1.78), (7.32, 1.88), (6.66, 1.96), (6.6, 1.86), (6.66, 1.76)], flank), cyan, n, coal, .045, .05, .07)
        # Tow eye.
        cube((.78, 1.08, 7.92), (.2, .2, .26), steel, .03)
        ring = [V((.78, .84 + .15 * math.cos(k * math.tau / 10), 8.0 - .02 + .0 + .13 * math.sin(k * math.tau / 10) - .05)) for k in range(9)]
        rail(ring, .035, handle)
    cube((0, 1.52, 7.92), (1.14, .64, .18), graphite, .05)
    cube((0, 1.6, 8.0), (.78, .17, .06), coal, .025)
    lamp([(-.33, 1.555, 8.02), (.33, 1.555, 8.02), (.33, 1.645, 8.02), (-.33, 1.645, 8.02)], cyan, (0, 0, 1), None)
    for k in range(3):
        cube((0, 1.3 + .045 * k, 8.01), (.7 - .1 * k, .02, .02), pitch)
    tube([(-.55, 1.08, 7.9), (.55, 1.08, 7.9)], .11, coal, 10)
    cube((0, 1.13, 7.72), (2.0, .16, .5), graphite, .05)


def visor():
    """The bone brow over the windscreen, and the roof step behind it."""
    a, b = 4.78, 2.98
    y0, y1 = 4.13, 4.4
    pts = [V((-1.5, y0, a)), V((1.5, y0, a)), V((1.86, y1 - .06, 3.55)), V((1.8, y1, b)), V((-1.8, y1, b)), V((-1.86, y1 - .06, 3.55))]
    n = normal_of(pts, (0, 1, 0))
    under = [p - n * .02 for p in pts]
    top = [p + n * .12 for p in pts]
    crown = [V((p.x * .86, p.y + (.32 if p.z > 4 else .25), p.z - (.2 if p.z > 4 else 0))) for p in pts]
    m = V((0, 4.2, 3.8))
    loops = [under, top, crown]
    for l0, l1 in zip(loops, loops[1:]):
        for i in range(6):
            k = (i + 1) % 6
            quad(l0[i], l0[k], l1[k], l1[i], cream, (l0[i] + l0[k]) / 2 - m + V((0, .1, 0)))
    add(flat(crown, (0, 1, 0))[0], [tuple(range(6))], cream)
    add(flat(under, (0, -1, 0))[0], [tuple(range(6))], coal)
    cube((0, 4.19, 4.79), (2.3, .15, .1), coal, .03)
    lamp([(-1.02, 4.15, 4.84), (1.02, 4.15, 4.84), (1.02, 4.23, 4.84), (-1.02, 4.23, 4.84)], cyan, (0, 0, 1), None)
    h = lambda z: 4.455 + (4.55 - z) * .135
    plate([(-.72, h(4.3), 4.3), (.72, h(4.3), 4.3), (.86, h(3.5), 3.5), (-.86, h(3.5), 3.5)], red, .07, (0, 1, .2), .025)
    with side():
        plate([(.98, h(4.25), 4.25), (1.2, h(4.25), 4.25), (1.36, h(3.6), 3.6), (1.02, h(3.6), 3.6)], coal, .04, (0, 1, .2), .02)


def truss():
    """Bone bracing over the step between cockpit and hold, dark between its members."""
    S, E = V((*SHOULDER, FORE)), V((*ROOF, FORE))
    low = V((2.75, 2.46, FORE))
    n1 = normal_of([WB, S, WQ], (1, .4, .4))
    n2 = normal_of([WQ, S, E], (1, 1, 1))
    m = WB.lerp(WQ, .56)
    for corners, n in (((WB, S, m), n1), ((m, S, WQ), n1), ((WQ, S, E), n2)):
        rim([p + n * .0 for p in corners], .13, cream, .12, n, .025)
    plate([WB, low, S], cream, .1, (1, 0, .2), .025, 0)
    stroke([WB + V((0, .06, 0)), WQ], .22, cream, .16, n1, .03, .0)
    # The hoop where the hold begins.
    stroke([V((*SHOULDER, FORE - .12)), V((*ROOF, FORE - .12))], .34, cream, .1, SLOPE, .03)
    stroke([flank(FORE - .13, 1.72), flank(FORE - .13, 3.8)], .3, cream, .1, (1, 0, 0), .03)
    # Belt along the ledge and down to the chin.
    nf = V((.1125, 0, 1)).cross(V((0, 1, 0)))
    nf = nf if nf.x > 0 else -nf
    stroke([flank(2.35, 2.36), flank(5.2, 2.2), flank(6.02, 1.4)], .34, cream, .1, nf, .03)
    bolts([flank(z, y) + nf.normalized() * .1 for z, y in ((5.15, 2.18), (4.2, 2.26), (3.2, 2.32), (5.85, 1.62))], nf)
    # Red cheek with the mark.
    red_pts = [(5.68, 1.46), (5.02, 2.06), (2.55, 2.16), (2.55, 1.46)]
    plate(onto(red_pts, flank), red, .06, nf, .02)
    ahead = (flank(4, 1) - flank(3, 1)).normalized()
    mountain(flank(3.85, 1.8) + nf.normalized() * .06, ahead, (0, 1, 0), .6, nf)
    bolts([flank(z, y) + nf.normalized() * .06 for z, y in ((5.4, 1.53), (2.65, 1.55), (2.65, 2.07), (4.95, 1.98))], nf, .022, redder)
    # Small vent in the upper face, as on the picture.
    c = (S + E + WQ) / 3
    lamp([c + V((.0, .0, .0)) + d for d in (V((.12, -.1, -.02)), V((-.02, .02, -.13)), V((-.14, .1, .0)), V((0, -.02, .12)))], panel, n2, coal, .03, .02)


def skirt():
    X, f = V((1, 0, 0)), flank
    # Skirt armour along the bottom.
    for z0, z1 in ((2.2, .45), (.35, -1.75), (-1.85, -4.1)):
        plate(onto([(z0, 1.52), (z1, 1.52), (z1, 1.7), (z0, 1.7)], f), coal, .05, X)
        plate([V((2.05, .9, z0)), V((2.05, .9, z1)), V((2.72, 1.47, z1)), V((2.72, 1.47, z0))], graphite, .06, (1, -1.1, 0), .025)
    for z in (1.3, -.9, -3.0, -7.3):
        a, b = V((2.24, 1.055, 0)), V((2.5, 1.28, 0))
        lamp([a + V((0, 0, z - .22)), a + V((0, 0, z + .22)), b + V((0, 0, z + .22)), b + V((0, 0, z - .22))],
             amber, (1, -1.1, 0), coal, .05, .04, .06)


def flanks():
    X = V((1, 0, 0))
    f = flank
    skirt()
    # The big cargo door: a bone octagon, ribbed red leaf, amber lamps and handles.
    door = onto(oct2(0, 2.68, 3.5, 2.06, .4), f)
    inner = rim(door, .19, cream, .15, X, .035)
    rim(inner, .05, coal, .1, X, .012, floor=red)
    pts, _ = flat(inner, X)
    leaf = shrink(pts, X, .1)
    plate(leaf, red, .045, X, .02)
    for k in range(6):
        y = 1.98 + .27 * k
        w = 2.66 if .1 < k / 5 < .9 else 2.3
        cube((2.81, y, 0), (.075, .085, w), redder, .026)
    for y, up in ((3.61, 1), (1.76, -1)):
        lamp(onto([(-.5, y - .1), (.5, y - .1), (.62, y), (.5, y + .1), (-.5, y + .1), (-.62, y)], f), amber, X, coal, .045, .06, .13)
    for z in (1.62, -1.62):
        grip(f(z * .905, 2.2) + X * .14, f(z * .905, 3.2) + X * .14, X, .13, .042)
    bolts([f(z, y) + X * .15 for z in (-1.6, 1.6) for y in (2.05, 3.35)] + [f(z, y) + X * .15 for z in (-1.15, 1.15) for y in (1.75, 3.61)], X, .03, steel)
    # Portholes: four small lit boxes in a riveted red wall.
    for i, z in enumerate((-2.42, -3.12, -3.82, -4.52)):
        hole = oct2(z, 2.75, .54, .48, .11)
        wide = [(z + a * .323, 2.75 + b * .32) for a, b in ((-1, -1), (1, -1), (1, -1), (1, 1), (1, 1), (-1, 1), (-1, 1), (-1, -1))]
        around([f(*q) + X * .045 for q in wide], [f(*q) + X * .045 for q in hole], red, X)
        inner = rim(onto(hole, f), .06, coal, .085, X, .02, floor=pitch)
        lamp(onto([(z - .15, 2.71), (z + .15, 2.71), (z + .15, 2.83), (z - .15, 2.83)], f), amber, X, graphite, .02, .03, .005)
        plate(onto([(z + .335, 1.84), (z - .335, 1.84), (z - .335, 2.4), (z + .335, 2.4)] if i < 2 else
                   [(z + .335, 2.38), (z - .335, 2.38), (z - .335, 2.4), (z + .335, 2.4)], f), red, .045, X, .012, .006)
        plate(onto([(z + .335, 3.1), (z - .335, 3.1), (z - .335, 3.68), (z + .335, 3.68)], f), red, .045, X, .012, .006)
    bolts([f(z, y) + X * .045 for z in (-2.16, -2.86, -3.56, -4.26) for y in (3.17, 3.61)], X, .02, redder)
    # Red beside the door, front and back, and up to the aft block.
    plate(onto([(2.0, 1.76), (1.78, 1.76), (1.78, 3.68), (2.0, 3.68)], f), red, .045, X)
    plate(onto([(-1.8, 1.84), (-2.06, 1.84), (-2.06, 3.68), (-1.8, 3.68)], f), red, .045, X)
    plate(onto([(-4.9, 2.42), (-6.1, 2.42), (-6.1, 3.68), (-4.9, 3.68)], f), red, .045, X)
    # Bone line that climbs over the rear leg.
    stroke(onto([(-1.8, 1.76), (-3.55, 1.76), (-4.15, 2.3), (-5.9, 2.3), (-6.22, 2.62)], f), .15, cream, .1, X, .03)
    plate(onto([(-4.02, 1.55), (-4.3, 2.16), (-6.2, 2.16), (-6.2, 1.55)], f), coal, .05, X)
    plate(onto([(-4.5, 1.7), (-4.62, 2.05), (-5.95, 2.05), (-5.95, 1.7)], f), graphite, .06, X, .03, 0, .05)
    # Aft block: graphite wall with pressed octagons, hinges and long lamps.
    plate(onto([(-6.28, 1.56), (-7.84, 1.56), (-7.84, 3.72), (-6.28, 3.72)], f), graphite, .05, X, .03)
    for y in (1.98, 2.5, 3.02, 3.46):
        h = .42 if y < 3.3 else .3
        plate(onto(oct2(-7.06, y, .82, h, .12), f), coal, .035, X, .03, 0, .05)
    for z in (-6.48, -7.66):
        for a, b in ((1.95, 2.5), (2.56, 3.4)):
            lamp(onto([(z - .055, a), (z + .055, a), (z + .055, b), (z - .055, b)], f), amber, X, coal, .02, .03, .05)
    for y in (2.15, 3.3):
        cube((2.77, y, -6.28), (.14, .24, .3), graphite, .03)
        tube([(2.81, y - .15, -6.26), (2.81, y + .15, -6.26)], .045, steel, 6)
    for z in (-6.75, -7.06, -7.37):
        lamp(onto([(z - .12, 1.63), (z + .12, 1.63), (z + .12, 1.7), (z - .12, 1.7)], f), amber, X, None, 0, .04, .05)
    # The chamfer: red and bone shells in turn, on past the pods.
    for z0, z1, c, k0, k1 in ((1.98, .35, red, .06, .94), (.27, -1.85, cream, .1, .94), (-1.93, -2.75, red, .06, .94),
                              (-2.83, -4.6, cream, .1, .94), (-7.12, -7.68, red, .06, .94)):
        plate([slope(z0, k0), slope(z1, k0), slope(z1, k1), slope(z0, k1)], c, .1, SLOPE, .035)
    for z0, z1 in ((1.8, .6), (-.1, -1.5)):
        plate([slope(z0, .3), slope(z1, .3), slope(z1, .72), slope(z0, .72)], red if z0 > 1 else cream, .03, SLOPE, .02, 0, .1)
    # Eaves: a coal gutter under the chamfer.
    tube([(2.78, 3.75, 2.1), (2.78, 3.75, -6.2)], .055, coal, 6)


PIVOT = V((2.94, 4.2, -5.9))        # the shaft's end, in the pod's inner wall
POD = 3.8                           # middle of the pod, clear of all that stands out from the flank


def nacelle():
    """Twin intake pod, high at the rear. The client tilts it about the shaft until the
    exhausts point down, so every side of it is finished and none comes near the hull."""
    cx, cy = POD, PIVOT.y
    def ring(z, w, h, c, dy=0):
        return octagon(cx, cy + dy, w, h, c, z)
    def loft(rows, color):
        loops = [ring(*r) for r in rows]
        for l0, l1 in zip(loops, loops[1:]):
            for i in range(8):
                k = (i + 1) % 8
                mid = (l0[i] + l0[k]) / 2 - V((cx, cy, l0[i].z))
                quad(l0[i], l0[k], l1[k], l1[i], color, mid + V((0, 0, (l1[0].z - l0[0].z) * -.001)))
        return loops
    # Bone heads fore and aft, red and graphite between.
    loft([(-2.62, 1.6, 1.12, .3), (-2.76, 1.78, 1.3, .36), (-4.35, 1.78, 1.3, .36), (-4.45, 1.6, 1.12, .3)], cream)
    loft([(-4.4, 1.6, 1.12, .3), (-6.4, 1.6, 1.12, .3)], graphite)
    loft([(-6.32, 1.6, 1.12, .3), (-6.42, 1.78, 1.3, .36), (-7.5, 1.78, 1.3, .36), (-7.72, 1.6, 1.12, .3)], cream)
    top, out = cy + .56, cx + .8
    plate([(cx - .48, top, -4.52), (cx + .48, top, -4.52), (cx + .48, top, -6.3), (cx - .48, top, -6.3)], red, .08, (0, 1, 0), .03)
    plate([(out, cy - .2, -4.52), (out, cy + .24, -4.52), (out, cy + .24, -6.3), (out, cy - .2, -6.3)], red, .08, (1, 0, 0), .03)
    corner = V((1, 1, 0))
    plate([(cx + .53, top - .03, -4.55), (out - .03, cy + .29, -4.55), (out - .03, cy + .29, -6.27), (cx + .53, top - .03, -6.27)], redder, .06, corner, .02)
    lamp([(out, cy - .06, -5.0), (out, cy + .1, -5.0), (out, cy + .1, -5.62), (out, cy - .06, -5.62)], cyan, (1, 0, 0), coal, .045, .05, .08)
    # Its underside looks ahead when it is tilted, its inner side is seen over the hull.
    low, back = cy - .56, cx - .8
    plate([(cx - .48, low, -4.52), (cx + .48, low, -4.52), (cx + .48, low, -6.3), (cx - .48, low, -6.3)], red, .08, (0, -1, 0), .03)
    lamp([(cx - .3, low, -4.72), (cx + .3, low, -4.72), (cx + .3, low, -4.84), (cx - .3, low, -4.84)], amber, (0, -1, 0), coal, .04, .04, .08)
    for z in (-3.1, -3.55, -4.0, -6.75, -7.2):
        cube((cx, cy - .655, z), (.72, .05, .18), coal)
    plate([(back, cy - .2, -4.52), (back, cy + .24, -4.52), (back, cy + .24, -5.36), (back, cy - .2, -5.36)], red, .05, (-1, 0, 0), .02)
    drum(back + .02, PIVOT.x, .42, graphite)
    for z in (-3.1, -3.55, -4.0, -6.75, -7.2):
        cube((cx, cy + .655, z), (.72, .05, .18), coal, .015)
    plate([(cx + .05, cy + .65, -2.85), (cx + .5, cy + .65, -2.85), (cx + .5, cy + .65, -2.98), (cx + .05, cy + .65, -2.98)], red, .03, (0, 1, 0), .01)
    # Mouths: two octagons each end. A bone web between them, slats inside.
    for z, face in ((-2.62, 1), (-7.72, -1)):
        o = V((0, 0, face))
        outer = octagon(cx, cy, 1.6, 1.12, .3, z)
        add(flat(outer, o)[0], [tuple(range(8))], graphite)
        for s in (-1, 1):
            mouth = octagon(cx + s * .39, cy, .74, .84, .2, z)
            rim(mouth, .085, cream, .1, o, .03)
            deep = shrink(flat(mouth, o)[0], o, .085)
            rim(deep, .05, coal, .06, o, .012, floor=pitch)
            for k in range(5):
                cube((cx + s * .39, cy - .24 + k * .12, z + face * .03), (.5 if 0 < k < 4 else .42, .035, .07), graphite, 0, turn('X', 28 * face))
            v = [(cx + s * .39 + s * .335, cy - .17, z), (cx + s * .39 + s * .335, cy + .17, z),
                 (cx + s * .39 + s * .29, cy + .17, z), (cx + s * .39 + s * .29, cy - .17, z)]
            lamp(v, amber, o, None, 0, .02, .09)
            h = [(cx + s * .39 - .16, cy + .385, z), (cx + s * .39 + .16, cy + .385, z), (cx + s * .39 + .16, cy + .34, z), (cx + s * .39 - .16, cy + .34, z)]
            lamp(h, amber, o, None, 0, .02, .09)


def drum(x0, x1, r, color, n=14):
    """A round of the pivot, from x0 to its face at x1."""
    loop = lambda x, r: [V((x, PIVOT.y + r * math.cos(k * math.tau / n), PIVOT.z + r * math.sin(k * math.tau / n))) for k in range(n)]
    edge = .02 if x1 > x0 else -.02
    loops = [loop(x0, r), loop(x1 - edge, r), loop(x1, r - .02)]
    for l0, l1 in zip(loops, loops[1:]):
        for i in range(n):
            k = (i + 1) % n
            quad(l0[i], l0[k], l1[k], l1[i], color, (l0[i] + l0[k]) / 2 - V((l0[i].x, PIVOT.y, PIVOT.z)) + V((edge * .01, 0, 0)))
    add(flat(loops[-1], (edge, 0, 0))[0], [tuple(range(n))], color)


def pylon():
    """What carries the pod: a stepped shoulder on the chamfer, a bearing and the shaft."""
    _, y, z = PIVOT
    cube((2.36, y - .02, z), (.72, .74, 2.3), graphite, .07)
    cube((2.46, y, z), (.72, .9, 1.3), coal, .08)
    drum(2.8, 2.87, .5, steel)
    drum(2.86, 3.1, .3, handle)


def roof():
    y = ROOF[1]
    # Spine plates and the rack with its load.
    plate([(-1.6, y, 2.1), (1.6, y, 2.1), (1.6, y, 1.2), (-1.6, y, 1.2)], graphite, .1, (0, 1, 0), .03)
    cube((0, y + .1, -1.35), (3.1, .14, 4.9), graphite, .04)
    for z in [1.0 - .47 * k for k in range(11)]:
        cube((0, y + .185, z), (2.7, .05, .1), coal, .012)
    plate([(-1.7, y, -4.0), (1.7, y, -4.0), (1.7, y, -5.6), (-1.7, y, -5.6)], graphite, .1, (0, 1, 0), .03)
    plate([(-1.7, y, -5.7), (1.7, y, -5.7), (1.7, y, -7.2), (-1.7, y, -7.2)], coal, .1, (0, 1, 0), .03)
    plate([(-.62, y + .1, -4.2), (.62, y + .1, -4.2), (.62, y + .1, -5.4), (-.62, y + .1, -5.4)], red, .06, (0, 1, 0), .02)
    for k in range(5):
        cube((0, y + .13, -5.95 - .24 * k), (2.2, .07, .09), pitch, .012)
    with side():
        x = 1.48
        for a, b in ((1.95, 1.2), (.95, -1.55), (-1.75, -3.75)):
            hi = y + (.34 if a > 1.5 else .56)
            rail([(x, y + .12, a), (x, hi - .08, a), (x, hi, a - .08), (x, hi, b + .08), (x, hi - .08, b), (x, y + .12, b)], .042)
            for z in ([] if a > 1.5 else [a - (a - b) / 3, b + (a - b) / 3]):
                tube([(x, y + .12, z), (x, hi, z)], .036, handle, 6)
        for z in (.95, -1.55, -1.75, -3.75):
            cube((x, y + .18, z), (.13, .1, .13), coal, .02)
    # Canvas roll.
    prof = octagon(0, 0, 1.15, 1.7, .36, 0)
    loops = []
    base = y + .22
    for z, k in ((.25, .8), (.12, .97), (-.35, 1), (-1.2, 1), (-1.42, .97), (-1.55, .8)):
        loops.append([V((p.y * k, base + .5 + p.x * k * .86, z)) for p in prof])
    pts = [p for l in loops for p in l]
    faces = [tuple(range(8)), tuple(range(len(pts) - 8, len(pts)))]
    for j in range(len(loops) - 1):
        for i in range(8):
            a, b = j * 8 + i, j * 8 + (i + 1) % 8
            faces.append((a, b, b + 8, a + 8))
    shape(pts, faces, olive, .03, 1, False)
    for z in (-.12, -1.12):
        loop = [V((p.y * 1.025, base + .5 + p.x * .9, 0)) for p in prof]
        for i in range(8):
            a, b = loop[i], loop[(i + 1) % 8]
            m = (a + b) / 2
            d = (b - a)
            ang = math.degrees(math.atan2(d.y, d.x))
            cube((m.x, m.y, z), (d.length + .02, .035, .12), tan, 0, turn('Z', ang))
    cube((0, base + .52, .27), (.8, .4, .1), olive, .03)
    cube((.86, base + .42, -.62), (.1, .34, .42), olive, .03)
    cube((-.86, base + .42, -.62), (.1, .34, .42), olive, .03)
    # Two hard cases behind it.
    cube((0, base + .43, -2.6), (2.0, .84, 1.75), crate, .1)
    cube((0, base + .62, -2.6), (2.05, .07, 1.8), graphite, .02)
    for s in (-1, 1):
        for z in (-2.12, -3.08):
            cube((s * 1.03, base + .6, z), (.06, .3, .16), handle, .02)
            cube((s * 1.05, base + .47, z), (.06, .12, .2), handle, .02)
        for z in (-1.75, -3.45):
            cube((s * .72, base + .43, z), (.16, .86, .1), graphite, .025)
        cube((s * .55, base + .6, -3.5), (.16, .3, .06), handle, .02)


def aft_ring():
    Z, O = AFT, V((0, 0, -1))
    # Contour of the hull, the wide octagon inside it, and the frame of the opening itself.
    out = [(BELLY[0], BELLY[1]), CHINE, SHOULDER, ROOF]
    contour = [V((x, y, Z)) for x, y in out] + [V((-x, y, Z)) for x, y in reversed(out)]
    mouth = [(1.74, 1.12), (2.02, 1.42), (2.02, 3.62), (1.4, 4.34)]
    wide = [V((x, y, Z)) for x, y in mouth] + [V((-x, y, Z)) for x, y in reversed(mouth)]
    around(contour, wide, graphite, O)
    back = [V((x, y, -7.7)) for x, y in mouth] + [V((-x, y, -7.7)) for x, y in reversed(mouth)]
    m = V((0, 2.7, 0))
    for i in range(8):
        k = (i + 1) % 8
        mid = (wide[i] + wide[k]) / 2
        quad(wide[i], wide[k], back[k], back[i], coal, (m.x - mid.x, m.y - mid.y, 0))
    # The seat the closed ramp lies in: 3.44 wide, up to 4.11.
    seat = [V((1.72, 1.12, -7.7)), V((1.72, 1.3, -7.7)), V((1.72, 4.0, -7.7)), V((1.4, 4.12, -7.7))]
    seat = [V((1.72, 1.12, -7.7)), V((1.72, 1.42, -7.7)), V((1.72, 4.11, -7.7)), V((.9, 4.11, -7.7))]
    seat += [V((-p.x, p.y, p.z)) for p in reversed(seat)]
    around(back, seat, cream, O)
    quad((-1.72, 4.11, -7.7), (1.72, 4.11, -7.7), (1.72, 4.11, -7.3), (-1.72, 4.11, -7.3), coal, (0, -1, 0))
    with side():
        quad((1.72, 1.12, -7.7), (1.72, 4.11, -7.7), (1.72, 4.11, -7.3), (1.72, 1.12, -7.3), coal, (-1, 0, 0))
        # Rim armour: graphite cheeks, red shoulders.
        stroke([V((2.38, 1.35, Z)), V((2.38, 3.62, Z)), V((1.62, 4.55, Z)), V((.7, 4.55, Z))], .6, graphite, .1, O, .04)
        plate([V((2.02, .9, Z)), V((2.7, 1.5, Z)), V((2.7, 1.9, Z)), V((2.1, 1.35, Z)), V((1.76, 1.05, Z))], coal, .08, O, .02, .012, .02)
        for a, b, w in ((2.2, 3.35, .13), (1.62, 1.98, .11)):
            x = 2.4
            lamp([(x - w, a, Z), (x + w, a, Z), (x + w, b, Z), (x - w, b, Z)], amber, O, coal, .06, .04, .1)
        for y in (2.08, 3.5):
            cube((2.4, y, Z - .1), (.4, .09, .07), coal, .02)
        lamp([(1.42, 4.6, Z), (1.02, 4.6, Z), (1.02, 4.5, Z), (1.42, 4.5, Z)], amber, O, coal, .03, .03, .1)
        # The bone post at the edge, with its handle.
        plate([V((1.735, 1.5, -7.7)), V((1.99, 1.5, -7.7)), V((1.99, 3.62, -7.7)), V((1.735, 3.9, -7.7))], cream, .05, O, .015)
        grip((1.87, 2.25, -7.75), (1.87, 3.3, -7.75), O, .1, .038)
        bolts([V((1.79, y, -7.75)) for y in (1.7, 2.05, 3.45)], O, .022, steel)
        # Shoulder shells wrap the edge above the pods' roots.
        for z0, z1 in ((-7.74, -8.0),):
            a, b = V((*SHOULDER, 0)), V((*ROOF, 0))
            p = [a + (b - a) * .18, a + (b - a) * .98]
            for q0, q1, c in ((p[0], p[1], red),):
                o = SLOPE * .1
                shape([q + V((0, 0, z)) + d for z in (z0, z1) for q, d in ((q0, -o), (q1, -o), (q1, o), (q0, o))],
                      [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], c, .03)
    cube((0, 4.74, -7.87), (2.0, .2, .26), cream, .04)
    with side():
        cube((1.45, 4.74, -7.87), (.92, .2, .26), red, .04)
    cube((0, 4.56, Z - .08), (1.5, .16, .1), coal, .04)
    lamp([(-.56, 4.52, Z - .135), (.56, 4.52, Z - .135), (.56, 4.6, Z - .135), (-.56, 4.6, Z - .135)], cyan, O, None, 0, .005)
    # Sill under the ramp's hinge.
    quad((-1.74, 1.12, Z), (1.74, 1.12, Z), (1.74, 1.12, -7.62), (-1.74, 1.12, -7.62), coal, (0, 1, 0))
    quad((-1.74, 1.12, -7.62), (1.74, 1.12, -7.62), (1.74, 1.4, -7.62), (-1.74, 1.4, -7.62), coal, O)
    plate([(-1.5, .9, Z), (1.5, .9, Z), (1.5, 1.08, Z), (-1.5, 1.08, Z)], coal, .06, O)
    for x in (-.8, 0, .8):
        lamp([(x - .2, .95, Z), (x + .2, .95, Z), (x + .2, 1.02, Z), (x - .2, 1.02, Z)], amber, O, None, 0, .02, .06)


def underside():
    for z0, z1 in ((2.9, .9), (.7, -1.4), (-1.6, -4.1)):
        plate([(-1.8, .85, z0), (1.8, .85, z0), (1.8, .85, z1), (-1.8, .85, z1)], coal, .05, (0, -1, 0), .02)
        plate([(-.7, .8, z0 - .2), (.7, .8, z0 - .2), (.7, .8, z1 + .2), (-.7, .8, z1 + .2)], graphite, .05, (0, -1, 0), .02)
    with side():
        tube([(1.2, .82, 2.8), (1.2, .82, -4.0)], .06, steel, 6)


# ---- moving parts ---------------------------------------------------------------------------
TILT = math.atan2(1.4, 4.2)
MAIN = 2.69                         # the ramp's first leaf; the rest is the lip
REACH = math.hypot(1.4, 4.2) - MAIN
LIFT = .09                          # the lip's hinge stands this far over the deck


def on_ramp(x, up, along):
    """Ramp coordinates: x across, `up` off the walking surface, `along` from the hinge."""
    return V((x, 1.4 - math.sin(TILT) * along + math.cos(TILT) * up,
              -7.6 - math.cos(TILT) * along - math.sin(TILT) * up))


LEAN = Matrix.Rotation(-TILT, 3, 'X')
UP = on_ramp(0, 1, 0) - on_ramp(0, 0, 0)


def ramp_cube(x, up, along, size, color, bevel=0):
    cube(on_ramp(x, up, along), size, color, bevel, Matrix.Rotation(-TILT, 3, 'X'))


def tread_rows(first, last, n, half):
    step = (last - first) / n
    for k in range(n):
        a, b = first + step * k + .035, first + step * (k + 1) - .035
        pts = [(-half + .07, a), (half - .07, a), (half, a + .06), (half, b - .06), (half - .07, b), (-half + .07, b), (-half, b - .06), (-half, a + .06)]
        plate([on_ramp(x, 0, s) for x, s in pts], grit, .012, UP, .012, 0, .001)


def ramp():
    t = .13
    a, b = .0, MAIN
    corner = lambda x, u, s: on_ramp(x, u, s)
    w = 1.7
    shape([corner(x, u, s) for s in (a, b) for x, u in ((-w, -t), (w, -t), (w, 0), (-w, 0))],
          [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], tread, .012)
    tread_rows(.1, MAIN - .04, 7, 1.18)
    with side():
        # Edge light strips and curbs.
        for s0, s1 in ((.18, .78), (.98, 1.58), (1.78, 2.38)):
            lamp([on_ramp(1.3, 0, s0), on_ramp(1.42, 0, s0), on_ramp(1.42, 0, s1), on_ramp(1.3, 0, s1)], amber, UP, coal, .025, .02)
        ramp_cube(1.64, .02, MAIN / 2, (.12, .06, MAIN - .02), graphite, .015)
        for s in (.12, 1.35, 2.5):
            ramp_cube(1.64, -.02, s, (.15, .12, .2), coal, .02)
        # Knuckles of the lip.
        ramp_cube(1.52, .05, MAIN - .07, (.1, .11, .13), steel, .015)
    part('stern_face')(t)


def stern_face(t):
    # Outer face. Shut, this is the ship's stern: a pressed octagon between long lamps.
    dn = -UP
    face = lambda pts: [on_ramp(x, -t, s) for x, s in pts]
    plate(face([(-1.66, .05), (1.66, .05), (1.66, 2.2), (1.2, 2.64), (-1.2, 2.64), (-1.66, 2.2)]), graphite, .05, dn, .03, 0)
    ring = face([(-.86, .22), (.86, .22), (1.08, .44), (1.08, 2.02), (.72, 2.44), (-.72, 2.44), (-1.08, 2.02), (-1.08, .44)])
    rim([p + dn * .05 for p in ring], .09, coal, .05, dn, .02)
    for i, s in enumerate((.62, 1.12, 1.62, 2.1)):
        half = .86 if i < 3 else .7
        pts = [(-half + .12, s - .2), (half - .12, s - .2), (half, s - .08), (half, s + .08), (half - .12, s + .2), (-half + .12, s + .2), (-half, s + .08), (-half, s - .08)]
        plate([p + dn * .05 for p in face(pts)], coal, .035, dn, .03, 0)
    with side():
        for s0, s1 in ((.3, .95), (1.02, 2.1)):
            lamp([p + dn * .05 for p in face([(1.28, s0), (1.42, s0), (1.42, s1), (1.28, s1)])], amber, dn, coal, .03, .03)
        cube(on_ramp(1.2, -t - .06, 2.42), (.3, .06, .08), steel, .015, Matrix.Rotation(-TILT, 3, 'X'))
    lamp([p + dn * .05 for p in face([(-.3, .1), (.3, .1), (.3, .17), (-.3, .17)])], amber, dn, None, 0, .02)


def lip():
    # A wedge: its walking side carries the ramp's line to the ground, its underside lies on it.
    w, s0, s1 = 1.7, MAIN, MAIN + REACH
    def under(s):
        y = on_ramp(0, 0, s).y
        return -min(.1, max(.008, y / math.cos(TILT)))
    ks = [s0 + .008, s0 + REACH * .72, s1]
    pts, faces = [], []
    for s in ks:
        for x, u in ((-w, under(s)), (w, under(s)), (w, 0), (-w, 0)):
            pts.append(on_ramp(x, u, s))
    faces = [(0, 1, 2, 3), (8, 9, 10, 11)]
    for j in (0, 4):
        for i in range(4):
            k = (i + 1) % 4
            faces.append((j + i, j + k, j + k + 4, j + i + 4))
    shape(pts, faces, tread)
    tread_rows(MAIN + .04, MAIN + REACH - .3, 3, 1.18)
    # Hazard bar at the foot.
    z0, z1 = MAIN + REACH - .24, MAIN + REACH - .1
    add(flat([on_ramp(x, .004, s) for x, s in ((-1.5, z0), (1.5, z0), (1.5, z1), (-1.5, z1))], UP)[0], [(0, 1, 2, 3)], coal)
    for k in range(9):
        x = -1.4 + k * .33
        add(flat([on_ramp(x + a, .008, s) for a, s in ((0, z0), (.17, z0), (.24, z1), (.07, z1))], UP)[0], [(0, 1, 2, 3)], handle)
    # Its underside is the cabin's aft wall in flight.
    dn = -UP
    low = lambda pts: [on_ramp(x, under(s), s) for x, s in pts]
    for s in (MAIN + .42, MAIN + .92):
        plate(low([(-.98, s - .2), (.98, s - .2), (1.1, s - .08), (1.1, s + .08), (.98, s + .2), (-.98, s + .2), (-1.1, s + .08), (-1.1, s - .08)]), coal, .02, dn, .012, 0)
    lamp(low([(-.5, MAIN + .08), (.5, MAIN + .08), (.5, MAIN + .15), (-.5, MAIN + .15)]), cyan, dn, None, 0, .02)
    with side():
        lamp(low([(1.3, MAIN + .2), (1.4, MAIN + .2), (1.4, MAIN + 1.1), (1.3, MAIN + 1.1)]), amber, dn, None, 0, .02)
        for a, b in ((.12, .68), (.86, 1.42)):
            lamp([on_ramp(1.3, 0, MAIN + a), on_ramp(1.42, 0, MAIN + a), on_ramp(1.42, 0, MAIN + b), on_ramp(1.3, 0, MAIN + b)], amber, UP, coal, .025, .02)
        ramp_cube(1.52, .05, MAIN + .07, (.1, .11, .13), steel, .015)


def ramp_rail(s):
    """Rails stand on the first leaf and fold flat on it before it closes."""
    x = 1.6 * s
    h = .95
    posts = (.22, 1.25, 2.28)
    top = lambda a, u=h: on_ramp(x, 0, a) + V((0, u, 0))
    rail([top(posts[0], .04), top(posts[0], h - .1), top(posts[0] + .08, h), top(posts[2] - .1, h), top(posts[2], h - .12), top(posts[2], .04)], .036)
    tube([top(posts[1], .04), top(posts[1])], .032, handle, 8)
    for a in posts:
        cube(top(a, .07), (.1, .1, .12), steel, .02)


HIP = (2.4, 1.12)
ANKLE = (3.14, .36)
SHIN = V((ANKLE[0] - HIP[0], ANKLE[1] - HIP[1], 0))


def leg(z, lean):
    """Bone frame with two hydraulic struts. `lean` tips it toward the ship's end."""
    d = SHIN.normalized()
    n = V((-d.y, d.x, 0))            # outward and up
    n = n if n.x > 0 else -n
    L = SHIN.length
    at = lambda u, v, h=0: V((HIP[0], HIP[1], z)) + d * v + V((0, 0, u + lean * .34 * v / L)) + n * h
    outer = [at(-.7, -.1), at(.7, -.1), at(.92, L * .55), at(1.0, L + .1), at(-1.0, L + .1), at(-.92, L * .55)]
    inner = [at(-.38, .1), at(.38, .1), at(.54, L * .55), at(.6, L - .04), at(-.6, L - .04), at(-.54, L * .55)]
    for sign, h in ((1, .13), (-1, .13)):
        around([p + n * sign * h for p in outer], [p + n * sign * h for p in inner], cream, n * sign)
    c = at(0, L / 2)
    for i in range(6):
        k = (i + 1) % 6
        for loop, sgn in ((outer, 1), (inner, -1)):
            mid = (loop[i] + loop[k]) / 2 - c
            quad(loop[i] - n * .13, loop[k] - n * .13, loop[k] + n * .13, loop[i] + n * .13, cream, mid * sgn)
    # A raised web on the frame, for the light to catch.
    for s in (-1, 1):
        stroke([at(s * .56, .02, .13), at(s * .74, L * .55, .13), at(s * .8, L, .13)], .2, cream, .04, n, .02)
        bolts([at(s * .56, .03, .17), at(s * .79, L * .95, .17)], n, .055, graphite, .03)
        # Struts lean with the frame: amber collars, bright rod.
        a, b = at(s * .18, -.02, .03), at(s * .23, L + .05, .03)
        e = b - a
        tube([a, a + e * .34], .1, handle, 10, True)
        tube([a + e * .3, a + e * .78], .064, steel, 10, True)
        tube([a + e * .72, b], .112, handle, 10, True)
        tube([a + e * .33, a + e * .37], .118, coal, 10)
        tube([a + e * .7, a + e * .74], .126, coal, 10)
    cube(at(0, -.02), (.3, .3, 1.24), coal, .05, turn('Z', math.degrees(math.atan2(d.y, d.x))))


# The outline of a foot, by maker: square for Rivet, a squircle for Lumen.
SOLE = {'rivet': [(-.8, -1), (.8, -1), (1, -.88), (1, .88), (.8, 1), (-.8, 1), (-1, .88), (-1, -.88)],
        'default': [(-.2, -1), (.2, -1), (1, -.45), (1, .45), (.2, 1), (-.2, 1), (-1, .45), (-1, -.45)],
        'lumen': [tuple(math.copysign(abs(f(math.tau * (k + .5) / 16)) ** .55, f(math.tau * (k + .5) / 16)) for f in (math.cos, math.sin)) for k in range(16)],
        }.get(MAKER)


def foot(z, lean):
    cx, cz = ANKLE[0] + .06, z + lean * .34
    w, l = 1.4, 2.3
    def ring(k, y, c=.42):
        a, b = w / 2 * k[0], l / 2 * k[1]
        if MAKER != 'switchback':
            return [V((cx + x * a, y, cz + q * b)) for x, q in SOLE]
        return [V((cx + x, y, cz + q)) for x, q in ((-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c))]
    loops = [ring((.96, .96), .0), ring((1, 1), .06), ring((1, 1), .16), ring((.8, .84), .24, .34), ring((.78, .82), .3, .33)]
    m = V((cx, 0, cz))
    for j, (l0, l1) in enumerate(zip(loops, loops[1:])):
        for i in range(len(l0)):
            k = (i + 1) % len(l0)
            mid = (l0[i] + l0[k]) / 2 - m
            quad(l0[i], l0[k], l1[k], l1[i], coal if j != 2 else graphite, V((mid.x, .2 if j == 2 else 0, mid.z)))
    add(flat(loops[-1], (0, 1, 0))[0], [tuple(range(len(l0)))], graphite)
    add(flat(loops[0], (0, -1, 0))[0], [tuple(range(len(l0)))], pitch)
    cube((cx - .02, .34, cz), (.6, .16, 1.9), coal, .04)
    # Lamp and hazard bars on the slanted top, all round.
    for (nx, nz, half, run) in ((1, 0, w / 2, .5), (0, 1, l / 2, .22), (0, -1, l / 2, .22)):
        n = V((nx, .9 if nx else .55, nz)).normalized()
        u = V((nz, 0, -nx)) if nx == 0 else V((0, 0, 1))
        a, b = V((cx + nx * w / 2, .165, cz + nz * l / 2)), V((cx + nx * w / 2 * .8, .24, cz + nz * l / 2 * .84))
        n = normal_of([a - u, a + u, b + u, b - u], (nx, 1, nz))
        p = lambda t, k: a + (b - a) * k + u * t
        if nx:
            lamp([p(-.62, .2), p(-.12, .2), p(-.12, .8), p(-.62, .8)], amber, n, None, 0, .02)
            for k in range(3):
                t = .1 + k * .19
                add([q + n * .006 for q in flat([p(t, .12), p(t + .11, .12), p(t + .16, .88), p(t + .05, .88)], n)[0]], [(0, 1, 2, 3)], handle)
        else:
            for k in range(3):
                t = -.26 + k * .19
                add([q + n * .006 for q in flat([p(t, .12), p(t + .11, .12), p(t + .16, .88), p(t + .05, .88)], n)[0]], [(0, 1, 2, 3)], handle)


# ---- cabin ----------------------------------------------------------------------------------
IN = [(2.0, FLOOR), (2.0, 3.3), (1.2, 4.2)]     # half of the cabin's section
END, FRONT = -7.3, 3.0
RIBS = [END + (FRONT - END) / 7 * k for k in range(8)]
INWARD = V((-(4.2 - 3.3), -.8, 0)).normalized()  # off the sloping panel, into the cabin
GATE = [(1.2, FLOOR), (1.2, 3.2), (.76, 3.66)]   # opening to the cockpit


def section(half, z):
    return [V((x, y, z)) for x, y in half] + [V((-x, y, z)) for x, y in reversed(half)]


def arch(half, z0, z1, depth, color, bevel=.03):
    """A rib that follows a section, `depth` proud of it, open at the floor."""
    outer = [V((x, y, 0)) for x, y in half] + [V((-x, y, 0)) for x, y in reversed(half)]
    n = V((0, 0, 1))
    ext = [V((outer[0].x, FLOOR - 1, 0))] + outer[1:-1] + [V((outer[-1].x, FLOOR - 1, 0))]
    pts, _ = flat(ext, n)
    def inset(d):
        ring = shrink(pts, n, d)
        ring = [p for p in ring]
        out = []
        for p in ring:
            q = p.copy()
            if q.y < FLOOR:
                q.y = FLOOR
            out.append(q)
        return sorted(out, key=lambda p: math.atan2(p.x, p.y - 2.2))
    a, b, c = inset(0), inset(depth - bevel), inset(depth)
    m = V((0, 2.6, 0))
    rows = [(a, z0), (b, z0), (c, z0 + bevel), (c, z1 - bevel), (b, z1), (a, z1)]
    for r, ((l0, w0), (l1, w1)) in enumerate(zip(rows, rows[1:])):
        for i in range(5):
            q = [l0[i] + n * w0, l0[i + 1] + n * w0, l1[i + 1] + n * w1, l1[i] + n * w1]
            mid = (l0[i] + l0[i + 1]) / 2
            want = {0: V((0, 0, -1)), 4: V((0, 0, 1))}.get(r, m - mid)
            pts4, _ = flat(q, want)
            add(pts4, [(0, 1, 2, 3)], color)


def liner():
    # Floor, walls, slopes and ceiling, all looking in.
    quad((-2, FLOOR, -7.62), (2, FLOOR, -7.62), (2, FLOOR, FRONT + .1), (-2, FLOOR, FRONT + .1), coal, (0, 1, 0))
    quad((-1.2, 4.2, END), (1.2, 4.2, END), (1.2, 4.2, FRONT), (-1.2, 4.2, FRONT), rib, (0, -1, 0))
    with side():
        quad((2, FLOOR, END), (2, 3.3, END), (2, 3.3, FRONT), (2, FLOOR, FRONT), rib, (-1, 0, 0))
        quad((2, 3.3, END), (1.2, 4.2, END), (1.2, 4.2, FRONT), (2, 3.3, FRONT), rib, INWARD)
        for z0, z1 in zip(RIBS, RIBS[1:]):
            a, b, m = z0 + .16, z1 - .16, (z0 + z1) / 2
            # Wall panels, pressed twice.
            for y0, y1 in ((1.5, 2.28), (2.36, 3.22)):
                plate([(2, y0, a), (2, y1, a), (2, y1, b), (2, y0, b)], wall, .035, (-1, 0, 0), .02)
                plate([(1.965, y0 + .1, a + .12), (1.965, y1 - .1, a + .12), (1.965, y1 - .1, b - .12), (1.965, y0 + .1, b - .12)], wall, .02, (-1, 0, 0), .015)
            # The sloping panel with its lamp.
            c = lambda k, z: V((2 - .8 * k, 3.3 + .9 * k, z))
            plate([c(.06, a), c(.94, a), c(.94, b), c(.06, b)], wall, .035, INWARD, .02)
            lamp([c(.32, m - .3), c(.68, m - .3), c(.68, m + .3), c(.32, m + .3)], warm, INWARD, rib, .075, .045, .03)
            # Ceiling: a large light, vents beside it.
            quad((1.15, 4.17, a), (.62, 4.17, a), (.62, 4.17, b), (1.15, 4.17, b), wall, (0, -1, 0))
            for k in range(4):
                cube((.88, 4.16, m - .21 + .14 * k), (.34, .03, .05), pitch)
        # Raceways along the walls.
        for y in (3.29,):
            tube([(1.95, y, END + .1), (1.95, y, FRONT - .1)], .035, coal, 6)
    for z0, z1 in zip(RIBS, RIBS[1:]):
        m = (z0 + z1) / 2
        plate([(-.6, 4.2, m - .42), (.6, 4.2, m - .42), (.6, 4.2, m + .42), (-.6, 4.2, m + .42)], wall, .05, (0, -1, 0), .03)
        lamp([(-.5, 4.15, m - .2), (.5, 4.15, m - .2), (.5, 4.15, m + .2), (-.5, 4.15, m + .2)], warm, (0, -1, 0), rib, .05, .03)
    for z in RIBS[1:-1]:
        arch(IN, z - .1, z + .1, .1, rib)
        with side():
            lamp([(1.9, 2.9, z - .035), (1.9, 3.2, z - .035), (1.9, 3.2, z + .035), (1.9, 2.9, z + .035)], amber, (-1, 0, 0), coal, .012, .015)


def stern():
    """Inside of the stern: the octagon round the opening, and its forward face."""
    hole = [(1.695, FLOOR), (1.695, 3.42), (1.02, 4.09)]
    around(section(IN, END), section(hole, END), wall, (0, 0, 1))
    pocket = [(1.72, 1.12), (1.72, 4.11), (1.0, 4.11)]
    around(section(pocket, END - .02), section([(1.695, 1.12)] + hole[1:], END - .02), coal, (0, 0, -1))
    h0, h1 = section(hole, END - .02), section(hole, END)
    for i in range(5):
        quad(h0[i], h0[i + 1], h1[i + 1], h1[i], coal, V((0, 2.6, 0)) - V((h0[i].x + h0[i + 1].x, h0[i].y + h0[i + 1].y, 0)) / 2)
    arch(IN, END, END + .16, .12, rib)
    with side():
        n = V((0, 0, 1))
        plate([(1.72, 1.5, END), (1.88, 1.5, END), (1.88, 3.26, END), (1.72, 3.36, END)], cream, .17, n, .02)
        lamp([(1.905, 2.9, END + .17), (1.975, 2.9, END + .17), (1.975, 3.2, END + .17), (1.905, 3.2, END + .17)], amber, n, coal, .012, .02)
        grip((1.79, 1.95, END + .17), (1.79, 2.95, END + .17), n, .1, .034)
        lamp([(1.2, 3.86, END), (1.5, 3.55, END), (1.56, 3.62, END), (1.26, 3.93, END)], amber, n, None, 0, .03, .01)
    lamp([(-.4, 4.09, END + .16), (.4, 4.09, END + .16), (.4, 4.18, END + .16), (-.4, 4.18, END + .16)], cyan, (0, 0, 1), coal, .012, .02)


def deck():
    y = FLOOR
    up = (0, 1, 0)
    # Aisle mats, flush: the collider is the floor itself.
    n = 14
    z0, z1 = -7.5, 2.75
    step = (z1 - z0) / n
    for k in range(n):
        a, b = z0 + k * step + .03, z0 + (k + 1) * step - .03
        pts = [(-.7, a), (.7, a), (.76, a + .06), (.76, b - .06), (.7, b), (-.7, b), (-.76, b - .06), (-.76, a + .06)]
        plate([(x, y, z) for x, z in pts], tread if k % 2 else grit, .012, up, .012, 0)
    with side():
        plate([(.8, y, -7.55), (1.08, y, -7.55), (1.08, y, 2.8), (.8, y, 2.8)], graphite, .01, up, .01, 0)
        for k in range(12):
            z = -7.1 + .86 * k
            if z > 2.6:
                break
            lamp([(.83, y, z - .28), (.93, y, z - .28), (.93, y, z + .28), (.83, y, z + .28)], amber, up, coal, .015, .008, .01)
            # Tie-down ring in its cup.
            zz = z + .43
            cup = [V((a, y + .014, zz + b)) for a, b in ((.955, -.065), (1.065, -.065), (1.065, .065), (.955, .065))]
            hole = shrink(flat(cup, up)[0], V(up), .022)
            around(flat(cup, up)[0], hole, steel, up)
            add(hole, [(0, 1, 2, 3)], pitch)
            cube((1.01, y + .016, zz), (.02, .012, .08), steel)


def bulkhead():
    for z, face in ((FRONT, -1), (FRONT + .16, 1)):
        o = V((0, 0, face))
        body = IN if face < 0 else [(1.95, FLOOR), (2.62, 2.44), (1.72, 4.24)]
        around(section(body, z), section(GATE, z), wall, o)
        # Bone portal, stepped, with tall lamps.
        for w0, w1, t, c in ((0, .17, .1, cream), (.17, .25, .06, rib)):
            band = [(1.2 + w0, 1.2 + w1), (FLOOR, FLOOR)]
            g0 = [(1.2 + w0, FLOOR), (1.2 + w0, 3.2 + w0 * .4), (.76 + w0 * .4, 3.66 + w0)]
            g1 = [(1.2 + w1, FLOOR), (1.2 + w1, 3.2 + w1 * .4), (.76 + w1 * .4, 3.66 + w1)]
            a, b = section(g0, z), section(g1, z)
            a2, b2 = [p + o * t for p in a], [p + o * t for p in b]
            around(b2, a2, c, o)
            for i in range(5):
                mid = (b[i] + b[i + 1]) / 2 - V((0, 2.4, z))
                quad(b[i], b[i + 1], b2[i + 1], b2[i], c, mid)
                quad(a[i], a[i + 1], a2[i + 1], a2[i], c, -mid)
        with side():
            lamp([(1.25, 1.95, z), (1.32, 1.95, z), (1.32, 3.0, z), (1.25, 3.0, z)], amber, o, coal, .012, .02, .1)
            bolts([V((1.285, y, z)) + o * .1 for y in (1.6, 1.8, 3.12)], o, .018, steel)
        lamp([(-.34, 3.68, z), (.34, 3.68, z), (.34, 3.8, z), (-.34, 3.8, z)], cyan, o, coal, .03, .03, .1)
        # Red locker to the left, a service panel to the right.
        door = [(1.5, 1.5), (1.9, 1.5), (1.96, 1.58), (1.96, 3.1), (1.86, 3.24), (1.52, 3.24), (1.48, 3.2), (1.48, 1.52)]
        door = [V((x, y, z)) for x, y in door]
        rim([p + (p - V((1.72, 2.37, z))) * .05 for p in door], .05, cream, .05, o, .012)
        plate(door, red, .04, o, .015, .02)
        for y0, y1 in ((2.86, 3.14), (2.5, 2.76), (2.12, 2.4)):
            plate([V((x, y, z)) for x, y in ((1.56, y0), (1.88, y0), (1.88, y1), (1.56, y1))], redder, .02, o, .02, 0, .04)
        for k in range(5):
            cube((1.72, 1.68 + .06 * k, z + face * .05), (.26, .025, .02), pitch)
        grip(V((1.56, 2.2, z)) + o * .04, V((1.56, 2.75, z)) + o * .04, o, .09, .026)
        plate([V((x, y, z)) for x, y in ((-1.5, 1.6), (-1.93, 1.6), (-1.93, 2.5), (-1.5, 2.5))], rib, .05, o, .02)
        plate([V((x, y, z)) for x, y in ((-1.54, 2.62), (-1.9, 2.62), (-1.9, 3.1), (-1.54, 3.1))], graphite, .06, o, .02)
        lamp([(-1.62, 2.72, z), (-1.82, 2.72, z), (-1.82, 2.98, z), (-1.62, 2.98, z)], lamps['buttons'], o, coal, .02, .02, .06)
        bolts([V((x, y, z)) + o * .05 for x in (-1.55, -1.88) for y in (1.65, 2.45)], o, .018, steel)
    # The reveal of the opening.
    a, b = section(GATE, FRONT), section(GATE, FRONT + .16)
    for i in range(5):
        quad(a[i], a[i + 1], b[i + 1], b[i], cream, V((0, 2.4, FRONT)) - (a[i] + a[i + 1]) / 2)


def crew_gate():
    """Two low leaves: whoever sits behind them still sees the windscreen."""
    z = 2.86
    with side():
        rail([(1.17, FLOOR + .12, z), (1.17, FLOOR + .84, z), (1.09, FLOOR + .92, z), (.12, FLOOR + .92, z), (.04, FLOOR + .84, z), (.04, FLOOR + .12, z), (1.17, FLOOR + .12, z)], .03)
        cube((.6, FLOOR + .52, z), (.98, .62, .035), red, .015)
        for s in (-1, 1):
            plate([(.18, FLOOR + .66, z + s * .017), (1.02, FLOOR + .66, z + s * .017), (1.02, FLOOR + .78, z + s * .017), (.18, FLOOR + .78, z + s * .017)], redder, .012, (0, 0, s), .008)
            for k in range(3):
                x = .26 + .28 * k
                pts = [(x, .28), (x + .14, .28), (x + .24, .42), (x + .1, .42)]
                add(flat([(a, FLOOR + b, z + s * .0215) for a, b in pts], (0, 0, s))[0], [(0, 1, 2, 3)], handle)
        for y in (.3, .74):
            cube((1.19, FLOOR + y, z), (.06, .12, .1), steel, .015)
    cube((0, FLOOR + .62, z), (.1, .14, .09), coal, .02)


def bench_seat():
    """Drawn facing +Z with the eye over the origin's floor; hips .45 up."""
    lean = turn('X', -7)
    pad((0, .39, -.06), (.8, .13, .6))
    pad((0, .8, -.345), (.74, .7, .13), rot=lean)
    pad((0, 1.24, -.4), (.5, .24, .12), rot=lean)
    for x in (-.24, .24):
        cube((x, .455, -.06), (.02, .012, .5), tanner)
        cube((x, .8, -.278), (.02, .62, .012), tanner, 0, lean)
    cube((0, .3, -.08), (.78, .07, .56), graphite, .02)
    cube((0, .78, -.44), (.72, .96, .06), graphite, .02, lean)
    for x in (-.4, .4):
        cube((x, .42, -.3), (.05, .3, .26), graphite, .02)
        cube((x * 1.02, .44, -.28), (.03, .12, .12), steel, .015)
    # Webbing: two belts from the shoulders to a buckle on the cushion.
    for s in (-1, 1):
        cube((s * .15, .92, -.262), (.05, .52, .014), web, 0, lean @ turn('Z', s * 7))
        cube((s * .125, .74, -.236), (.075, .05, .02), steel, .006, lean)
        cube((s * .21, .47, -.12), (.05, .012, .3), web, 0, turn('Y', s * 24))
    cube((0, .56, -.225), (.1, .1, .04), steel, .015, lean)
    cube((0, .555, -.2), (.045, .045, .02), handle, .006, lean)


def bench():
    for z in (-5.2, -4.3, -3.4, -2.5, -1.6, -.7):
        with placed((1.45, FLOOR, z), -90):
            bench_seat()
    # One beam carries the row, on splayed feet.
    cube((1.56, FLOOR + .22, -2.95), (.16, .09, 5.4), graphite, .02)
    for z in (-5.62, -4.75, -3.85, -2.95, -2.05, -1.15, -.28):
        cube((1.6, FLOOR + .11, z), (.44, .2, .07), graphite, .02)
        cube((1.36, FLOOR + .03, z), (.16, .05, .14), coal, .015)


def lockers():
    prof = [(1.98, 3.16), (1.5, 3.16), (1.4, 3.27), (1.4, 3.5), (1.5, 3.7), (1.66, 3.68)]
    n = 5
    z0, z1 = -5.7, -.95
    step = (z1 - z0) / n
    for k in range(n):
        a, b = z0 + k * step + .012, z0 + (k + 1) * step - .012
        pts = [V((x, y, z)) for z in (a, b) for x, y in prof]
        shape(pts, [tuple(range(6)), tuple(range(6, 12))] + [(i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6) for i in range(6)], cream, .02)
        m = (a + b) / 2
        cube((1.39, 3.36, m), (.04, .11, .16), coal, .015)
        cube((1.37, 3.36, m), (.03, .035, .1), graphite, .008)
        lamp([(1.6, 3.16, m - .22), (1.7, 3.16, m - .22), (1.7, 3.16, m + .22), (1.6, 3.16, m + .22)], amber, (0, -1, 0), coal, .012, .02)
    # First aid at the forward end.
    cube((1.62, 3.4, -.62), (.42, .44, .52), red, .05)
    for y in (3.24, 3.56):
        cube((1.6, y, -.62), (.45, .05, .54), redder, .012)
    for w, h in ((.06, .22), (.22, .06)):
        cube((1.4, 3.4, -.62), (.02, h, w), white)
        cube((1.62, 3.4, -.352), (w, h, .02), white)


def rack():
    """Shelf, brackets and rails of the freight side. The cases are nodes of their own."""
    z0, z1 = -6.0, 1.5
    m, l = (z0 + z1) / 2, z1 - z0
    cube((-1.5, 2.52, m), (.98, .05, l), graphite, .012)
    cube((-.985, 2.52, m), (.07, .14, l), cream, .02)
    bolts([V((-.95, 2.52, z0 + .3 + .69 * k)) for k in range(11)], (1, 0, 0), .024, steel)
    for z in (z0, z1):
        s = 1 if z > 0 else -1
        pts = [(-1.98, 2.2), (-1.02, 2.44), (-.95, 2.46), (-.95, 2.6), (-1.98, 2.6)]
        plate([V((x, y, z)) for x, y in pts], cream, .06, (0, 0, s), .02, 0)
        plate([V((x, y, z)) for x, y in pts], cream, .02, (0, 0, -s), .01, 0)
        cube((-1.94, 2.4, z), (.12, 2.0, .16), cream, .03)
    for z in (-3.5, -1.0):
        cube((-1.95, 2.4, z), (.08, 1.96, .14), cream, .02)
        cube((-1.5, 2.46, z), (.9, .08, .1), graphite, .015)
    cube((-1.93, 3.44, m), (.09, .1, l), cream, .02, turn('Z', 0))
    cube((-1.5, FLOOR + .015, m), (.96, .03, l), graphite, .01)
    cube((-.985, FLOOR + .03, m), (.05, .06, l), coal, .015)


CASES = [(-4.75, 0), (-2.25, 0), (.25, 0), (-4.75, 1), (-2.25, 1), (.25, 1)]


def case(k):
    z, tier = CASES[k]
    w, h, l = .92, (.96, .8)[tier], (2.28, 2.1)[tier] - (.0, .14, .06)[k % 3]
    y = (FLOOR + .035, 2.548)[tier]
    x = -1.475
    c = y + h / 2
    face = x + w / 2
    cube((x, c, z), (w, h, l), crate, .085)
    cube((x, y + h * .6, z), (w + .035, .11, l + .035), cream, .02)
    # Pressed corners and a lid seam.
    for s in (-1, 1):
        for zz in (z + s * (l / 2 - .2), ):
            cube((face, y + h * .27, zz), (.05, h * .36, .2), graphite, .02)
            cube((face, y + h * .83, zz), (.05, h * .18, .2), graphite, .02)
        cube((x, y + h * .3, z + s * l / 2), (w * .6, h * .3, .04), graphite, .015)
    cube((face - .01, y + h * .3, z), (.05, h * .3, l * .3), graphite, .02)
    cube((face + .02, y + h * .6, z), (.06, .2, .12), handle, .015)
    cube((face + .05, y + h * .6 - .02, z), (.03, .07, .07), coal, .01)
    # Two straps: floor or shelf eye, up the face, over the lid, to the wall.
    for s in (-1, 1):
        zz = z + s * l * .27
        cube((face + .035, y + h * .5 - .02, zz), (.014, h - .1, .085), strap)
        cube((face - .02, y + h - .035, zz), (.15, .014, .085), strap, 0, turn('Z', -45))
        cube((x - .02, y + h + .012, zz), (w - .1, .014, .085), strap)
        cube((face + .05, y + h * .42, zz), (.03, .19, .13), steel, .012)
        cube((face + .07, y + h * .42, zz), (.025, .09, .085), strap, .006)
        cube((face + .06, y + h * .42 + .07, zz), (.045, .025, .11), steel, .006)
        cube((face + .035, y + .02, zz), (.03, .05, .11), steel, .01)
        cube((x - w / 2 + .1, y + h + .03, zz), (.09, .03, .1), steel, .01)


# ---- cockpit --------------------------------------------------------------------------------

def cockpit():
    up = (0, 1, 0)
    y = FLOOR
    zf = 5.98
    quad((-2.0, y, FRONT + .1), (2.0, y, FRONT + .1), (1.8, y, zf), (-1.8, y, zf), coal, up)
    for k in range(9):
        plate([(-.62, y, 3.24 + k * .17), (.62, y, 3.24 + k * .17), (.62, y, 3.37 + k * .17), (-.62, y, 3.37 + k * .17)], grit, .012, up, .012, 0)
    quad((0, WQ.y - .03, WQ.z), WQ, WR, (0, WR.y - .03, WR.z), rib, (0, -1, 0))
    quad((0, WQ.y - .03, WQ.z), (-WQ.x, WQ.y, WQ.z), (-WR.x, WR.y, WR.z), (0, WR.y - .03, WR.z), rib, (0, -1, 0))
    quad((-1.8, y, zf), (1.8, y, zf), WF, (-WF.x, WF.y, WF.z), pitch, (0, 0, -1))
    with side():
        a, c, d = V((1.97, y, FRONT + .1)), WF, WB
        w = (d - a).cross(c - a)
        b = V((a.x - (w.z * (zf - a.z)) / w.x, y, zf))      # one plane, so that panels lie on it
        quad(a, b, c, d, wall, (-1, 0, 0))
        n = normal_of([a, b, c, d], (-1, 0, 0))
        def P(z, h):
            k = (z - a.z) / (b.z - a.z)
            lo, hi = a.lerp(b, k), d.lerp(c, k)
            return lo.lerp(hi, h)
        plate([P(3.5, .12), P(4.95, .12), P(4.95, .84), P(3.5, .84)], red, .05, n, .02)
        plate([P(3.3, .9), P(5.9, .9), P(5.9, .99), P(3.3, .99)], coal, .06, n, .02)
        if MAKER == 'switchback':
            ahead = (P(5, .5) - P(4, .5)).normalized()
            mountain(P(3.95, .56) + n * .05, ahead, (V(up) - n * n.y).normalized(), .22, n)
        grip(P(4.25, .34) + n * .05, P(4.85, .34) + n * .05, n, .1, .03)
        lamp([(1.02, y, 3.4), (1.1, y, 3.4), (1.1, y, 4.0), (1.02, y, 4.0)], amber, up, coal, .012, .008, .004)
        for z in (3.45, 4.2, 4.95):
            lamp([(.68, y, z - .24), (.76, y, z - .24), (.76, y, z + .24), (.68, y, z + .24)], amber, up, coal, .012, .008, .004)
        # Overhead: red switch banks, tilted to the crew.
        o = V((0, -1, -.45)).normalized()
        e = V((0, .45, -1)).normalized()
        base = V((.98, 4.02, 4.02))
        sw = lambda x, k: base + V((x, 0, 0)) + e * k
        plate([sw(-.42, -.18), sw(.42, -.18), sw(.42, .18), sw(-.42, .18)], red, .05, o, .015, 0)
        for k in range(6):
            x = -.32 + .128 * k
            lamp([sw(x - .04, .1), sw(x + .04, .1), sw(x + .04, .13), sw(x - .04, .13)], amber, o, None, 0, .01, .05)
            if (k < 3):
                cube(sw(x, 0) + o * .07, (.05, .05, .08), handle, .01)
            else:
                tube([sw(x, .02) + o * .05, sw(x, -.02) + o * .13], .014, steel, 6)
        plate([(.28, 4.02, 4.16), (.5, 4.02, 4.16), (.5, 4.07, 3.86), (.28, 4.07, 3.86)], coal, .04, o, .01)
        lamp([(.55, 4.17, 3.3), (1.15, 4.17, 3.3), (1.15, 4.17, 3.5), (.55, 4.17, 3.5)], warm, (0, -1, 0), coal, .03, .06)
    # Mirror screen: the hold, seen from here.
    cube((0, 3.72, 4.5), (.7, .4, .09), coal, .035, turn('X', -10))
    cube((0, 3.97, 4.5), (.14, .2, .07), coal, .02)
    with placed((0, 3.72, 4.5)):
        r = turn('X', -10)
        pts = [r @ V((x, yy, -.047)) for x, yy in ((-.3, -.15), (.3, -.15), (.3, .15), (-.3, .15))]
        add(flat(pts, (0, 0, -1))[0], [(0, 1, 2, 3)], lamps['aft'])


# What the client moves and draws on, for the pilot (n = 0, at +X) and the copilot (n = 1).
CREW = (.85, -.85)
EYE = (2.65, 4.3)
YOKE = 10                                   # degrees: the horns' tops lean ahead by it
HORN, RISE = .185, .0975                    # a grip's middle: beside the hub, over it
GRIP = V((0, EYE[0] - .335, EYE[1] + .46))  # where that is, between both grips
CONSOLE = (2.2, 5.24)
# A dial's middle, width and height. As the crew reads them, left to right: +X is left.
DIALS = [(.46, .24, .27), (.215, .23, .23), (0, .22, .23), (-.215, .23, .23), (-.46, .24, .27)]
HUD = V((0, EYE[0], EYE[1] + .9))
HUD_W, HUD_H = .4, .24


def held(s):
    """A yoke's own frame, as a map into the ship: (to the crew's right, up the horns, to the chest) from the hub."""
    r = turn('X', YOKE)
    up, aft = r @ V((0, 1, 0)), r @ V((0, 0, -1))
    hub = V((s * CREW[0], GRIP.y, GRIP.z)) - up * RISE
    return lambda a, b, c: hub + V((-a, 0, 0)) + up * b + aft * c


def dial(cx, x, w, h, inset=0):
    u = turn('X', 20) @ V((0, 1, 0))
    c = V((cx + x, *CONSOLE)) - u * .015
    return [c + V((a * (w / 2 - inset), 0, 0)) + u * b * (h / 2 - inset) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def yoke(s):
    """A hub with the maker's mark between two upright grips, as thick as a fist closes round."""
    q, r = held(s), turn('X', YOKE)
    up, aft = r @ V((0, 1, 0)), r @ V((0, 0, -1))
    tube([q(0, 0, -.03), q(0, 0, -.2)], .026, steel, 8, True)
    if MAKER == 'lumen':
        egg = lambda k, c: [q(p.x * k, p.y * k, c) for p in oval(0, 0, .25, .15, 0, 20, 3.2)]
        roll([egg(.9, -.036), egg(1, -.022), egg(1, .018), egg(.9, .034)], cream, (None, cream), True)
        face = [q(p.x, p.y, .034) for p in oval(0, 0, .15, .105, 0, 16, 3.2)]
        plate(face, red, .006, aft, .003, 0)
    else:
        cube(q(0, 0, 0), (.25, .15, .07), graphite, .024, r)
        cube(q(0, 0, .037), (.15, .115, .02), red, .01, r)
        if MAKER == 'rivet':
            for a in (-.062, .062):
                for b in (-.045, .045):
                    tube([q(a, b, .046), q(a, b, .052)], .008, steel, 6, True)
    emblem(q(0, 0, .049 if MAKER != 'lumen' else .041), up, .046, aft, .001, cream if MAKER == 'lumen' else white)
    for t in (-1, 1):
        tall = .045 if MAKER != 'lumen' else .03
        lamp([q(t * .098 + a, b, .0355) for a, b in ((-.009, -tall), (.009, -tall), (.009, tall), (-.009, tall))], amber, aft, coal if MAKER != 'lumen' else None, .004, .004)
        # Arm and bend, then the grip. The grip is clear from .035 to .160.
        path = [(.11, -.036), (.152, -.035), (HORN - .004, -.012), (HORN, .035), (HORN, .162)]
        thick = [(.021, .019), (.02, .018), (.021, .019), (.021, .019), (.0205, .0185)]
        loops = []
        for i, ((a, b), (m, n)) in enumerate(zip(path, thick)):
            (a0, b0), (a1, b1) = path[max(0, i - 1)], path[min(len(path) - 1, i + 1)]
            d = math.hypot(a1 - a0, b1 - b0)
            ca, cb = (b1 - b0) / d, -(a1 - a0) / d
            loops.append([q(t * (a + ca * m * math.cos(k * math.tau / 10)), b + cb * m * math.cos(k * math.tau / 10), n * math.sin(k * math.tau / 10)) for k in range(10)])
        roll(loops[:4], cream if MAKER == 'lumen' else graphite)
        roll(loops[3:], coal)
        # A head with the thumb's button, over the fist.
        cube(q(t * HORN, .177, .002), (.05, .034, .054), cream if MAKER == 'lumen' else graphite, .01, r)
        cube(q(t * HORN, .192, .008), (.026, .012, .028), handle, .004, r)
        cube(q(t * HORN, .177, .029), (.028, .018, .008), handle, .003, r)


def instruments(s):
    o = turn('X', 20) @ V((0, 0, -1))
    for x, w, h in DIALS:
        add(flat([p + o * .018 for p in dial(CREW[0] * s, x, w, h, .012)], o)[0], [(0, 1, 2, 3)], dark)


def head_up(s):
    w, h = HUD_W / 2, HUD_H / 2
    c = V((CREW[0] * s, HUD.y, HUD.z))
    add(flat([c + V((a * w, b * h, 0)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], (0, 0, -1))[0], [(0, 1, 2, 3)], glass)


def page_uv(layer):
    """One page over a row of dials, and one over the head-up pane, as the crew reads them."""
    for f in bm.faces:
        name = nodes[f[owner] - 1][0]
        if not name.startswith(('screen.', 'hud.')):
            continue
        s = CREW[int(name[-1])]
        up = turn('X', leans.get(name, 0)) @ V((0, 1, 0))
        if name[0] == 's':
            w, h, c = 2 * DIALS[0][0] + DIALS[0][1] - .024, DIALS[0][2] - .024, V((s, *CONSOLE)) - up * .015
        else:
            w, h, c = HUD_W, HUD_H, V((s, HUD.y, HUD.z))
        for l in f.loops:
            d = l.vert.co - c
            l[layer].uv = (.5 - d.x / w, .5 + d.dot(up) / h)
        if name == 'screen.0':
            u = [l[layer].uv.x for l in f.loops]
            print('SHUTTLE screen %.3f x %.3f m, u %.4f to %.4f' % (w, h, min(u), max(u)))


def dash():
    # Shelf under the glass.
    with side():
        quad((0, 2.36, 5.42), (1.9, 2.36, 5.42), WF + V((0, -.02, 0)), (0, 2.4, 6.15), coal, (0, 1, 0))
        quad((1.9, 2.36, 5.42), (1.92, 1.98, 5.42), (1.9, 1.98, 6.0), WF, coal, (1, 0, 0))
    cube((0, 1.86, 5.6), (3.62, .92, .3), coal, .03)
    cube((0, 2.24, 5.5), (3.78, .26, .36), graphite, .05)
    for s in (-1, 1):
        cx = s * .85
        lean = turn('X', 20)
        o, u = lean @ V((0, 0, -1)), lean @ V((0, 1, 0))
        c = V((cx, *CONSOLE))
        cube(c - o * .09, (1.34, .42, .2), graphite, .04, lean)
        cube(c + u * .235 - o * .05, (1.42, .06, .34), coal, .02, lean)
        lamp([c + u * .185 + V((x, 0, 0)) + u * h for x, h in ((-.16, -.008), (.16, -.008), (.16, .008), (-.16, .008))], amber, o, None, 0, .014, .01)
        def screen(x, w, h, cell, dy=-.015):
            p = [c + V((x + a * w / 2, 0, 0)) + u * (dy + b * h / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            lamp(p, lamps[cell], o, coal, .012, .018, .01)
        for x, w, h in DIALS:
            rim(dial(cx, x, w, h), .012, coal, .018, o, .01, .01)
        for x in (.625, -.625):
            screen(x, .06, .25, 'buttons')
        # The yoke's column: a sleeve its shaft slides in, on a post between the knees.
        q = held(s)
        turned = turn('X', YOKE)
        cube(q(0, -.012, -.175), (.12, .088, .14), graphite, .02, turned)
        cube(q(0, -.012, -.112), (.1, .07, .014), coal, .006, turned)
        a, b = q(0, -.03, -.2), V((cx, 1.45, 5.3))
        slope_ = turn('X', -math.degrees(math.atan2(b.z - a.z, a.y - b.y)))
        cube((a + b) / 2, (.1, (a - b).length, .12), coal, .02, slope_)
        front = slope_ @ V((0, 0, -1))
        cube(a.lerp(b, .3) + front * .06, (.07, .2, .012), graphite, .005, slope_)
        lamp([a.lerp(b, k) + front * .067 + V((x, 0, 0)) for x, k in ((-.025, .16), (.025, .16), (.025, .13), (-.025, .13))], amber, front, None, 0, .004)
        # The head-up display's stand on the glare shield.
        w, h = HUD_W / 2, HUD_H / 2
        at = lambda x, y, z=.006: V((cx + x, HUD[1] + y, HUD[2] + z))
        cube((cx, 2.455, HUD[2] + .06), (.3, .04, .13), graphite, .012, turn('X', 20))
        lamp([(cx + x, 2.479 + .36 * z, HUD[2] + .06 + z) for x, z in ((-.09, -.035), (.09, -.035), (.09, .035), (-.09, .035))], ember if MAKER != 'lumen' else cyan, (0, 1, -.36), coal, .012, .006)
        for t in (-1, 1):
            if MAKER == 'lumen':
                rail([at(t * .12, -.2, .03), at(t * .17, -h - .03), at(t * (w + .008), -h + .02), at(t * (w + .008), h * .4)], .007, cream, 8)
            else:
                m = .011 if MAKER == 'rivet' else .008
                cube(at(t * (w + m), (-h - .09 + h) / 2, .004), (m * 2, HUD_H + .09, .018), graphite, .003)
                cube(at(t * (w + m), h - .02, .002), (m * 2 + .004, .035, .022), {'rivet': red, 'switchback': red}.get(MAKER, cream), .003)
        cube(at(0, -h - .007), (HUD_W + .01, .012, .014), cream if MAKER == 'lumen' else graphite, .003)
    # Pedestal between the seats.
    cube((0, 1.66, 5.2), (.36, .56, .72), graphite, .04)
    cube((0, 1.95, 5.14), (.32, .06, .6), coal, .02, turn('X', 10))
    for s in (-1, 1):
        for k in range(2):
            cube((s * .07, 2.0 - k * .02, 5.28 - k * .15), (.07, .06, .09), handle, .015, turn('X', 25))
        tube([(s * .06, 1.96, 4.98), (s * .06, 2.08, 4.94)], .016, steel, 6)
        cube((s * .06, 2.1, 4.935), (.045, .05, .04), coal, .012)
        cube((s * .186, 1.7, 5.05), (.015, .3, .3), redder, .008)
    lamp([(-.1, 1.84, 4.84), (.1, 1.84, 4.84), (.1, 1.87, 4.84), (-.1, 1.87, 4.84)], amber, (0, 0, -1), None, 0, .004)


def crew_seat():
    """Faces +Z. The eye of who sits in it is 1.25 over the origin, at z 0."""
    lean = turn('X', -9)
    pad((0, .39, .02), (.56, .15, .6), bevel=.06)
    for s in (-1, 1):
        pad((s * .27, .43, .02), (.1, .14, .56), bevel=.04)
        pad((s * .25, .82, -.29), (.12, .66, .16), rot=lean, bevel=.045)
        pad((s * .37, .66, -.02), (.09, .07, .4), bevel=.03)
        cube((s * .37, .58, -.12), (.07, .12, .3), graphite, .02)
    pad((0, .82, -.32), (.5, .74, .14), rot=lean, bevel=.05)
    pad((0, 1.29, -.38), (.42, .28, .14), rot=lean, bevel=.05)
    cube((0, .8, -.42), (.58, .82, .09), graphite, .035, lean)
    cube((0, .72, -.475), (.38, .5, .04), coal, .02, lean)
    pad((0, 1.29, -.44), (.4, .27, .06), rot=lean, bevel=.025)
    n = lean @ V((0, 0, -1))
    emblem(V((0, 1.29, -.44)) + n * .031, lean @ V((0, 1, 0)), .1, n, lift=.002)
    cube((0, .27, 0), (.56, .12, .6), graphite, .03)
    cube((0, .12, 0), (.34, .24, .42), coal, .03)
    cube((0, .025, 0), (.6, .05, .7), graphite, .015)
    for s in (-1, 1):
        cube((s * .13, .96, -.236), (.05, .5, .014), web, 0, lean)
        cube((s * .11, .78, -.216), (.075, .05, .02), steel, .006, lean)


def crew_seats():
    for s in (-1, 1):
        with placed((s * .85, FLOOR, 4.27)):
            crew_seat()


# ---- the other makers' outsides ---------------------------------------------------------------
# Same hull, same reach: flank dress stays inside x 2.88 where a pod turns, and nothing on the
# roof stands higher than Switchback's load.
LEDGE = V((1, 0, .1125)).normalized()     # off the cheek, ahead of the hold


def facets():
    """The step between cockpit and hold, its three triangles as one closed cover."""
    S, E, low = V((*SHOULDER, FORE)), V((*ROOF, FORE)), V((2.75, 2.46, FORE))
    return S, E, low, normal_of([WB, S, WQ], (1, .4, .4)), normal_of([WQ, S, E], (1, 1, 1))


def operator():
    """The operator's plate on both chamfers and on a board over the stern: a node of its own."""
    marks = {
        # Lintel over an arch, twin rising slashes, ring and dot.
        'rivet': [[(-.95, .3), (.95, .3), (.95, .62), (-.95, .62)]] + bow(.42, .74, 0, 180, 10, 0, -.6) ,
        'switchback': [slash(-.85, .42, 1.2, .5, -.6), slash(-.07, .42, 1.2, .5, -.6)],
        'lumen': bow(.45, .68, 0, 360, 20) + [[(.2 * math.cos(k * math.tau / 10), .2 * math.sin(k * math.tau / 10)) for k in range(10)]],
    }[MAKER]

    def board(c, up, n, w, h, size, lift):
        u = up.cross(n)
        at = lambda a, b, k=0: c + u * a + up * b + n * k
        plate([at(-w / 2, -h / 2), at(w / 2, -h / 2), at(w / 2, h / 2), at(-w / 2, h / 2)], swatch, .05, n, .015, 0, lift)
        ink(at(0, 0), up, size, n, marks, paper, lift + .054)
    for s in (1, -1):
        n = V((SLOPE.x * s, SLOPE.y, 0))
        c = slope(-.79, .53)
        board(V((c.x * s, c.y, c.z)), V((-SLOPE.y * s, SLOPE.x, 0)), n, 1.35, .88, .5, .25 if MAKER == 'lumen' else .14)
    y = ROOF[1] + .55
    board(V((0, y, -7.44)), V((0, 1, 0)), V((0, 0, -1)), 1.7, .84, .52, 0)
    board(V((0, y, -7.4)), V((0, 1, 0)), V((0, 0, 1)), 1.7, .84, .52, 0)
    cube((0, y, -7.42), (1.7, .84, .04), swatch)
    cube((0, ROOF[1] + .1, -7.42), (1.3, .1, .16), coal)


# ---- nobody's: the shuttle as it comes ---------------------------------------------------------

def nose_default():
    """A pointed graphite cap under a bone hood, slim lamps standing on its corners."""
    def hood(x, z):
        return V((x, 2.3 - (z - 6.3) * .16 if z < 7.55 else 2.1 - (z - 7.55) * .366, z))
    plate([hood(-1.05, 6.4), hood(1.05, 6.4), hood(.8, 7.52), hood(-.8, 7.52)], cream, .09, (0, 1, .2), .03)
    plate([hood(-.3, 6.6), hood(.3, 6.6), hood(.24, 7.3), hood(-.24, 7.3)], coal, .03, (0, 1, .2), .02, 0, .09)
    for k in range(5):
        c = hood(0, 6.7 + .125 * k)
        cube((0, c.y + .13, c.z), (.42, .025, .05), pitch)
    with side():
        plate([hood(1.12, 6.4), hood(2.22, 6.4), hood(1.82, 7.52), hood(.86, 7.52)], cream, .08, (0, 1, .2), .03)
        n = (flank(7.5, 1) - flank(6.4, 1)).cross(V((0, 1, 0)))
        n = n if n.x > 0 else -n
        plate(onto([(7.5, 1.32), (7.5, 1.62), (6.36, 1.72), (6.36, 1.36)], flank), coal, .05, n, .02)
        plate(onto([(7.5, 1.68), (7.5, 2.05), (6.36, 2.24), (6.36, 1.78)], flank), red, .06, n, .02)
    # The cap: four rings to a blunt point.
    def ring(z, w, y0, y1, c):
        return [V((x, y, z)) for x, y in ((-w + c, y0), (w - c, y0), (w, y0 + c), (w, y1 - c), (w - c, y1), (-w + c, y1), (-w, y1 - c), (-w, y0 + c))]
    roll([ring(7.5, 1.9, .96, 2.16, .3), ring(7.62, 1.9, .96, 2.14, .3), ring(7.95, 1.52, 1.1, 1.98, .28), ring(8.065, 1.14, 1.24, 1.8, .2)], graphite, (None, coal), False)
    lamp([(-.62, 1.47, 8.065), (.62, 1.47, 8.065), (.62, 1.56, 8.065), (-.62, 1.56, 8.065)], amber, (0, 0, 1), coal, .03, .02)
    with side():
        a, b = V((1.86, 0, 7.66)), V((1.55, 0, 7.92))
        n = V((b.z - a.z, 0, a.x - b.x)) * -1
        n = n if n.z > 0 else -n
        for k0, k1 in ((.02, .4), (.56, .94)):
            p, q = a.lerp(b, k0), a.lerp(b, k1)
            lamp([V((p.x, 1.38, p.z)), V((q.x, 1.38, q.z)), V((q.x, 1.8, q.z)), V((p.x, 1.8, p.z))], amber, n, coal, .025, .03, .0)
        cube((.8, 1.02, 7.72), (.5, .12, .5), coal, .03)


def visor_default():
    """A flat dark brow: the canopy runs back into the hull in one line."""
    a, b = 4.72, 2.98
    pts = [V((-1.5, 4.12, a)), V((1.5, 4.12, a)), V((1.84, 4.33, 3.55)), V((1.8, 4.4, b)), V((-1.8, 4.4, b)), V((-1.84, 4.33, 3.55))]
    n = normal_of(pts, (0, 1, 0))
    crown = [V((p.x * .84, p.y + (.16 if p.z > 4 else .2), p.z - (.34 if p.z > 4 else 0))) for p in pts]
    roll([[p - n * .02 for p in pts], [p + n * .06 for p in pts], crown], graphite, (coal, graphite), False)
    lamp([(-.5, 4.13, 4.745), (.5, 4.13, 4.745), (.5, 4.18, 4.745), (-.5, 4.18, 4.745)], cyan, (0, 0, 1), None)
    h = lambda z: 4.315 + (4.38 - z) * .19
    with side():
        plate([(.12, h(4.2), 4.2), (.95, h(4.2), 4.2), (1.2, h(3.3), 3.3), (.12, h(3.3), 3.3)], cream, .05, (0, 1, .2), .02)


def truss_default():
    """Closed: one bone cheek from the glass to the hold, with three gills."""
    S, E, low, n1, n2 = facets()
    plate([WB, S, WQ], cream, .1, n1, .03)
    plate([WQ, S, E], graphite, .08, n2, .025)
    plate([WB, low, S], cream, .08, (1, 0, .2), .025, 0)
    c, d = WB.lerp(WQ, .38).lerp(S, .3), (WQ - WB).normalized()
    e = n1.cross(d).normalized()
    e = e if e.z < 0 else -e
    for k in range(3):
        q = c + d * .26 * k + n1 * .1
        w = .52 - .12 * k
        plate([q, q + d * .13, q + d * .13 + e * w, q + e * w], pitch, .012, n1, .008)
    # The hoop where the hold begins, dark and narrow.
    stroke([V((*SHOULDER, FORE - .06)), V((*ROOF, FORE - .06))], .16, graphite, .1, SLOPE, .03)
    stroke([flank(FORE - .06, 1.72), flank(FORE - .06, 3.8)], .16, graphite, .1, X, .03)
    # Cheek: bone, with the stripe that began on the nose running through it.
    plate(onto([(6.25, 2.24), (6.25, 1.78), (2.42, 2.02), (2.42, 2.42)], flank), red, .06, LEDGE, .02)
    plate(onto([(5.9, 1.74), (5.62, 1.42), (2.42, 1.46), (2.42, 1.96)], flank), cream, .06, LEDGE, .02)
    bolts([flank(z, y) + LEDGE * .06 for z, y in ((5.5, 1.5), (2.55, 1.54), (2.55, 1.88))], LEDGE, .022, graphite)


def flanks_default():
    f = flank
    skirt()
    # The stripe: down from the roof behind the cockpit, then straight to the stern.
    y0, y1 = 2.3, 2.84
    plate(onto([(2.12, 3.72), (1.12, 3.72), (.26, y1), (-.16, y1), (-.16, y0), (.62, y0)], f), red, .06, X, .02)
    plate(onto([(1.02, 3.72), (-.16, 3.72), (-.16, y1 + .07), (.24, y1 + .07)], f), cream, .06, X, .02)
    plate(onto([(2.12, 3.6), (2.12, 1.76), (-.16, 1.76), (-.16, y0 - .07), (.6, y0 - .07)], f), cream, .06, X, .02)
    # Cargo door: square, flush, the stripe running over it.
    inner = rim(onto(rect(-.26, -3.12, 1.7, 3.74, .16), f), .13, graphite, .12, X, .03)
    add([p + X * .01 for p in inner], [tuple(range(8))], pitch)
    for a, b in ((-.43, -1.66), (-1.72, -2.95)):
        plate(onto([(a, 1.87), (b, 1.87), (b, y0 - .03), (a, y0 - .03)], f), cream, .08, X, .02)
        plate(onto([(a, y0), (b, y0), (b, y1), (a, y1)], f), red, .08, X, .02)
        plate(onto([(a, y1 + .03), (b, y1 + .03), (b, 3.57), (a, 3.57)], f), cream, .08, X, .02)
        plate(onto([(a - .2, 3.04), (b + .2, 3.04), (b + .2, 3.4), (a - .2, 3.4)], f), cream, .02, X, .012, 0, .08)
    for z in (-1.5, -1.88):
        grip(f(z, 2.05) + X * .07, f(z, 3.2) + X * .07, X, .1, .034, graphite)
    lamp(onto(rect(-1.0, -2.4, 3.64, 3.7), f), amber, X, None, 0, .02, .115)
    # A ribbon of three windows in a dark band.
    plate(onto(rect(-3.26, -5.02, 2.95, 3.62, .12), f), graphite, .06, X, .025)
    for z in (-3.62, -4.14, -4.66):
        lamp(onto(rect(z + .2, z - .2, 3.12, 3.44, .06), f), amber, X, pitch, .035, .03, .055)
    plate(onto(rect(-5.1, -6.18, 2.91, 3.7), f), cream, .06, X, .02)
    plate(onto(rect(-3.24, -6.18, y0, y1), f), red, .06, X, .02)
    plate(onto([(-3.24, 1.76), (-4.0, 1.76), (-4.36, y0 - .07), (-3.24, y0 - .07)], f), cream, .06, X, .02)
    plate(onto([(-4.1, 1.72), (-6.18, 1.72), (-6.18, y0 - .07), (-4.46, y0 - .07)], f), graphite, .06, X, .025)
    for k in range(4):
        cube((2.81, 1.84 + .1 * k, -5.35), (.04, .035, 1.3), pitch)
    # Stern block.
    plate(onto(rect(-6.28, -7.84, 1.56, y0 - .06), f), graphite, .06, X, .025)
    plate(onto(rect(-6.28, -7.84, y0, y1), f), red, .06, X, .02)
    plate(onto(rect(-6.28, -7.84, y1 + .06, 3.72), f), cream, .06, X, .025)
    lamp(onto(rect(-7.55, -7.68, 3.0, 3.55), f), amber, X, coal, .025, .03, .06)
    lamp(onto(rect(-6.6, -7.5, 1.68, 1.75), f), amber, X, None, 0, .02, .06)
    # Chamfer: bone, one orange band where the stripe goes over the roof.
    for z0, z1, c, k0, k1 in ((2.12, 1.12, red, .04, .96), (1.04, -1.6, cream, .06, .94), (-1.68, -4.64, cream, .06, .94), (-7.12, -7.68, red, .06, .94)):
        plate([slope(z0, k0), slope(z1, k0), slope(z1, k1), slope(z0, k1)], c, .07, SLOPE, .025)
    for z in (.4, -.9, -2.6, -3.8):
        plate([slope(z + .3, .42), slope(z - .3, .42), slope(z - .3, .58), slope(z + .3, .58)], coal, .015, SLOPE, .01, 0, .07)
    tube([(2.78, 3.75, 2.1), (2.78, 3.75, -6.2)], .045, coal, 6)


def nacelle_default():
    """Bone cowl, orange collar, round nozzles."""
    cx, cy = POD, PIVOT.y
    ring = lambda z, w, h, c: octagon(cx, cy, w, h, c, z)
    roll([ring(-2.62, 1.56, 1.06, .28), ring(-2.82, 1.78, 1.3, .36), ring(-4.5, 1.78, 1.3, .36), ring(-4.56, 1.68, 1.2, .33)], cream, smooth=False)
    roll([ring(-4.5, 1.64, 1.16, .32), ring(-6.6, 1.64, 1.16, .32)], graphite, smooth=False)
    roll([ring(-4.72, 1.6, 1.1, .3), ring(-4.72, 1.78, 1.3, .36), ring(-5.1, 1.78, 1.3, .36), ring(-5.1, 1.6, 1.1, .3)], red, smooth=False)
    roll([ring(-6.5, 1.6, 1.1, .3), ring(-6.56, 1.78, 1.3, .36), ring(-7.0, 1.72, 1.24, .35), ring(-7.5, 1.5, 1.0, .3)], cream, (None, graphite), False)
    drum(cx - .8, PIVOT.x, .42, graphite)
    for s in (-1, 1):
        o = V((0, s, 0))
        plate([(cx - .42, cy + s * .58, -5.25), (cx + .42, cy + s * .58, -5.25), (cx + .42, cy + s * .58, -6.4), (cx - .42, cy + s * .58, -6.4)], coal, .05, o, .02)
        for k in range(4):
            cube((cx, cy + s * .64, -5.45 - .25 * k), (.6, .03, .08), pitch)
        plate([(cx - .46, cy + s * .65, -3.0), (cx + .46, cy + s * .65, -3.0), (cx + .46, cy + s * .65, -4.35), (cx - .46, cy + s * .65, -4.35)], cream, .025, o, .015)
    out = cx + .89
    lamp([(out, cy - .05, -3.2), (out, cy + .05, -3.2), (out, cy + .05, -4.2), (out, cy - .05, -4.2)], cyan, X, coal, .03, .03)
    # Intake: one wide mouth with a splitter.
    o = V((0, 0, 1))
    mouth = octagon(cx, cy, 1.4, .92, .24, -2.62)
    around(ring(-2.62, 1.56, 1.06, .28), mouth, cream, o)
    deep = [V((p.x, p.y, -2.95)) for p in shrink(flat(mouth, o)[0], o, .08)]
    roll([mouth, [V((cx + (p.x - cx) * .9, cy + (p.y - cy) * .86, -2.95)) for p in mouth]], coal, smooth=False)
    for f in list(bm.faces)[-8:]:
        f.normal_flip()
    add(flat(deep, o)[0], [tuple(range(8))], pitch)
    cube((cx, cy, -2.72), (.1, .84, .2), cream, .02)
    for k in range(4):
        cube((cx, cy - .27 + .18 * k, -2.84), (1.24, .04, .12), graphite, 0, turn('X', 20))
    # Nozzles.
    for s in (-1, 1):
        c = cx + s * .39
        loop = lambda r, z: [V((c + r * math.cos(k * math.tau / 12), cy + r * math.sin(k * math.tau / 12), z)) for k in range(12)]
        roll([loop(.36, -7.46), loop(.37, -7.62), loop(.33, -7.8), loop(.28, -7.8)], graphite, (None, None), True)
        roll([loop(.28, -7.8), loop(.24, -7.55)], coal, smooth=True)
        for f in list(bm.faces)[-12:]:
            f.normal_flip()
        add(flat(loop(.24, -7.55), (0, 0, -1))[0], [tuple(range(12))], pitch)
        lamp([(c - .15, cy - .02, -7.55), (c + .15, cy - .02, -7.55), (c + .15, cy + .02, -7.55), (c - .15, cy + .02, -7.55)], amber, (0, 0, -1), None, 0, .02)


def roof_default():
    """No load: a low spine, two tail fins and the aerials."""
    y = ROOF[1]
    plate([(-1.7, y, 2.12), (1.7, y, 2.12), (1.7, y, 1.12), (-1.7, y, 1.12)], red, .07, (0, 1, 0), .025)
    for z0, z1 in ((1.04, -2.0), (-2.08, -4.9)):
        for s in (-1, 1):
            plate([(s * .62, y, z0), (s * 1.75, y, z0), (s * 1.75, y, z1), (s * .62, y, z1)], cream, .07, (0, 1, 0), .025)
    plate([(-1.7, y, -5.0), (1.7, y, -5.0), (1.7, y, -7.5), (-1.7, y, -7.5)], graphite, .08, (0, 1, 0), .03)
    for k in range(6):
        cube((0, y + .1, -5.3 - .3 * k), (1.7, .06, .12), pitch)
    # The spine, a pod that rises from the brow and falls to the stern.
    ring = lambda z, w, h: [V((a * w, y + b * h, z)) for a, b in ((-1, 0), (-1, .55), (-.62, 1), (.62, 1), (1, .55), (1, 0))]
    roll([ring(.95, .4, .1), ring(.1, .56, .5), ring(-3.0, .56, .56), ring(-4.7, .4, .12)], cream, (cream, cream), False)
    for z in (-.35, -2.5):
        roll([ring(z, .5, .5), ring(z, .585, .585 * .98), ring(z - .3, .585, .585 * .98), ring(z - .3, .5, .5)], graphite, smooth=False)
    lamp([(-.12, y + .555, -1.1), (.12, y + .555, -1.1), (.12, y + .555, -1.9), (-.12, y + .555, -1.9)], amber, (0, 1, 0), coal, .03, .02)
    tube([(.95, y, -3.6), (.95, y + .3, -3.6)], .06, graphite, 8)
    tube([(.95, y + .28, -3.6), (.95, y + 1.18, -3.6)], .022, steel, 6)
    cube((.95, y + .8, -3.6), (.34, .03, .05), graphite)
    roll([[V((-.98 + r * math.cos(k * math.tau / 10), y + .07 + h, -3.5 + r * math.sin(k * math.tau / 10))) for k in range(10)] for r, h in ((.34, 0), (.34, .1), (.26, .24), (.1, .32))], graphite, (None, graphite), True)
    with side():
        # Fins lean out, bone with an orange head.
        lean = V((.34, 1.2, 0))
        def fin(k, z0, z1, w):
            c = V((1.5, y, 0)) + lean * k
            return [V((c.x - w, c.y, z0 - .12)), V((c.x, c.y, z0)), V((c.x + w, c.y, z0 - .12)), V((c.x + w, c.y, z1 + .05)), V((c.x, c.y, z1)), V((c.x - w, c.y, z1 + .05))]
        at = lambda k: (-5.0 - 1.35 * k, -7.5 - .28 * k)
        roll([fin(0, *at(0), .1), fin(.62, *at(.62), .075)], cream, smooth=False)
        roll([fin(.62, *at(.62), .078), fin(1, *at(1), .05)], red, (None, red), False)
        cube((1.5, y + .08, -6.25), (.36, .18, 2.3), graphite, .04)


def marks_default():
    """Registration only: no emblem."""
    for s in (1, -1):
        m = lambda v: V((v.x * s, v.y, v.z))
        letters('SD-41', m(flank(3.5, 1.65) + LEDGE * .06), (0, 1, 0), .28, m(LEDGE))
        letters('41', m(flank(-5.64, 3.3) + X * .06), (0, 1, 0), .4, m(X))


def leg_default(z, lean):
    """The frame is closed with a bone shield; one strut shows on either side of it."""
    at, L, n = shin(z, lean)
    slab([at(-.78, -.1), at(.78, -.1), at(.92, L * .55), at(.7, L + .1), at(-.7, L + .1), at(-.92, L * .55)], n, -.12, .1, graphite)
    plate([at(-.6, .0, .1), at(.6, .0, .1), at(.76, L * .52, .1), at(.52, L + .06, .1), at(-.52, L + .06, .1), at(-.76, L * .52, .1)], cream, .06, n, .025)
    plate([at(-.5, L * .3, .16), at(.5, L * .3, .16), at(.56, L * .5, .16), at(-.56, L * .5, .16)], red, .015, n, .01)
    for s in (-1, 1):
        tube([at(s * .86, .1, .02), at(s * .84, L, .02)], .075, steel, 8, True)
        tube([at(s * .86, .1, .02), at(s * .85, L * .45, .02)], .1, coal, 8, True)
        bolts([at(s * .46, .08, .16), at(s * .4, L * .92, .16)], n, .045, graphite, .025)
    lamp([at(-.2, L * .72, .16), at(.2, L * .72, .16), at(.2, L * .82, .16), at(-.2, L * .82, .16)], amber, n, coal, .025, .02)


def shin(z, lean):
    """Where a leg stands: a map of (along the ship, down the shin, outward), its length and its front."""
    d = SHIN.normalized()
    n = V((-d.y, d.x, 0))
    n = n if n.x > 0 else -n
    L = SHIN.length
    return (lambda u, v, h=0: V((HIP[0], HIP[1], z)) + d * v + V((0, 0, u + lean * .34 * v / L)) + n * h), L, n


def stern_face_default(t):
    """Two flat leaves with the stripe between them, and the number."""
    dn = -UP
    face = lambda pts, h=0: [on_ramp(x, -t, s) + dn * h for x, s in pts]
    plate(face([(-1.66, .05), (1.66, .05), (1.66, 2.2), (1.2, 2.64), (-1.2, 2.64), (-1.66, 2.2)]), graphite, .05, dn, .03, 0)
    plate(face([(-1.2, .24), (1.2, .24), (1.2, .78), (-1.2, .78)], .05), cream, .04, dn, .02)
    plate(face([(-1.2, .84), (1.2, .84), (1.2, 1.32), (-1.2, 1.32)], .05), red, .04, dn, .02)
    plate(face([(-1.2, 1.38), (1.2, 1.38), (1.2, 2.14), (.86, 2.48), (-.86, 2.48), (-1.2, 2.14)], .05), cream, .04, dn, .02)
    letters('SD-41', on_ramp(0, -t, 1.86) + dn * .09, on_ramp(0, 0, 1) - on_ramp(0, 0, 0), .4, dn)
    with side():
        for s0, s1 in ((.3, 1.1), (1.2, 2.0)):
            lamp(face([(1.36, s0), (1.46, s0), (1.46, s1), (1.36, s1)], .05), amber, dn, coal, .025, .03)
    lamp(face([(-.3, .1), (.3, .1), (.3, .17), (-.3, .17)], .05), amber, dn, None, 0, .02)


# ---- Rivet Works --------------------------------------------------------------------------------
# Graphite boxes, ochre plates with stepped corners, bolts to count from across the field.

def nose_rivet():
    def hood(x, z):
        return V((x, 2.3 - (z - 6.3) * .16 if z < 7.55 else 2.1 - (z - 7.55) * .366, z))
    up = (0, 1, .2)
    with side():
        plate([hood(.66, 6.42), hood(2.2, 6.42), hood(2.06, 6.8), hood(1.66, 7.16), hood(1.66, 7.46), hood(.66, 7.46)], red, .11, up, .025)
        bigbolt(hood(1.84, 6.62) + V((0, .11, 0)), up, .07)
        plate([hood(2.0, 6.98), hood(1.86, 7.46), hood(1.72, 7.46), hood(1.72, 7.24)], cream, .08, up, .02)
    # Raised middle with its slats.
    cube((0, 2.31, 6.92), (1.24, .3, 1.1), graphite, .05, turn('X', 9.1))
    for k in range(5):
        cube((0, 2.525 - .025 * k, 6.6 + .155 * k), (.92, .03, .07), pitch, 0, turn('X', 9.1))
    # A square front: grille in the middle, a lamp box on either side.
    cube((0, 1.62, 7.8), (3.0, .9, .5), graphite, .06)
    cube((0, 1.02, 7.72), (2.7, .28, .56), cream, .05)
    cube((0, 1.66, 8.015), (1.12, .66, .06), pitch)
    for k in range(5):
        cube((0, 1.42 + .12 * k, 8.035), (1.12, .05, .08), cream, 0, turn('X', 20))
    for x in (-.6, .6):
        cube((x, 1.66, 8.025), (.07, .74, .1), graphite, .02)
    with side():
        cube((1.06, 1.68, 7.955), (.74, .7, .22), cream, .05)
        lamp([(.8, 1.44, 8.065), (1.32, 1.44, 8.065), (1.32, 1.92, 8.065), (.8, 1.92, 8.065)], lamps['spare'], (0, 0, 1), coal, .05, .03, -.01)
        bigbolt((1.2, 1.04, 8.0), (0, 0, 1), .08)
        cube((.62, .96, 7.95), (.18, .26, .16), steel, .03)
        ring = [V((.62, .86 + .13 * math.cos(k * math.tau / 8), 7.945 + .11 * math.sin(k * math.tau / 8))) for k in range(8)]
        rail(ring, .035, handle)
        n = (flank(7.5, 1) - flank(6.4, 1)).cross(V((0, 1, 0)))
        n = (n if n.x > 0 else -n).normalized()
        plate(onto([(7.5, 1.32), (7.5, 2.06), (6.36, 2.24), (6.36, 1.38)], flank), graphite, .07, n, .025)
        plate(onto([(7.3, 1.52), (7.3, 1.96), (6.8, 2.03), (6.8, 1.52)], flank), red, .03, n, .015, .012, .07)
        lamp(onto([(6.68, 1.64), (6.68, 1.94), (6.46, 1.97), (6.46, 1.64)], flank), amber, n, coal, .035, .03, .07)
        bigbolt(flank(7.4, 1.42) + n * .07, n, .055)


def visor_rivet():
    """A slab for a brow, with a bar of four square lamps on it."""
    pts = [V((-1.62, 4.14, 4.86)), V((1.62, 4.14, 4.86)), V((1.9, 4.38, 3.5)), V((1.88, 4.46, 2.96)), V((-1.88, 4.46, 2.96)), V((-1.9, 4.38, 3.5))]
    n = normal_of(pts, (0, 1, 0))
    top = [p + n * .26 for p in pts]
    crown = [V((p.x * .95, p.y + .03, p.z - (.05 if p.z > 4 else 0))) for p in top]
    roll([pts, top, crown], graphite, (coal, graphite), False)
    h = lambda z: 4.435 + (4.8 - z) * .172
    plate([(-1.1, h(4.35), 4.35), (1.1, h(4.35), 4.35), (1.1, h(3.75), 3.75), (.8, h(3.45), 3.45), (-.8, h(3.45), 3.45), (-1.1, h(3.75), 3.75)], red, .06, (0, 1, .17), .02)
    cube((0, h(4.62) + .04, 4.62), (2.5, .1, .16), coal, .02)
    for x in (-.96, -.32, .32, .96):
        cube((x, h(4.62) + .2, 4.62), (.46, .28, .2), coal, .03)
        lamp([(x - .18, h(4.62) + .09, 4.72), (x + .18, h(4.62) + .09, 4.72), (x + .18, h(4.62) + .31, 4.72), (x - .18, h(4.62) + .31, 4.72)], lamps['spare'], (0, 0, 1), None, 0, .02)
    with side():
        bigbolt((1.5, h(4.1), 4.1), (0, 1, .17), .08)
        bigbolt((1.6, h(3.3), 3.3), (0, 1, .17), .08)


def truss_rivet():
    """Closed with bolted plate; a square post stands where the hold begins."""
    S, E, low, n1, n2 = facets()
    plate([WB, S, WQ], cream, .12, n1, .03)
    c = (WB + S + WQ) / 3
    plate([c + (p - c) * .55 for p in (WB, S, WQ)], graphite, .05, n1, .02, 0, .12)
    for p in (WB, S, WQ):
        bigbolt(c + (p - c) * .7 + n1 * .12, n1, .07)
    plate([WQ, S, E], graphite, .1, n2, .025)
    plate([WB, low, S], cream, .1, (1, 0, .2), .025, 0)
    stroke([V((*SHOULDER, FORE - .22)), V((*ROOF, FORE - .22))], .5, graphite, .16, SLOPE, .03)
    stroke([flank(FORE - .22, 1.52), flank(FORE - .22, 3.82)], .5, graphite, .16, X, .03)
    for y in (1.78, 2.62, 3.48):
        bigbolt((2.91, y, FORE - .22), X, .1)
    bigbolt(slope(FORE - .22, .5) + SLOPE * .16, SLOPE, .1)
    # Cheek: an ochre plate with a stepped corner in a graphite frame.
    plate(onto([(6.3, 2.28), (6.1, 1.4), (2.36, 1.44), (2.36, 2.44)], flank), graphite, .06, LEDGE, .02)
    plate(onto([(5.95, 2.14), (5.9, 1.86), (5.4, 1.86), (5.3, 1.54), (2.72, 1.56), (2.72, 2.3)], flank), red, .05, LEDGE, .02, 0, .06)
    for z, y in ((5.72, 1.62), (2.86, 1.7), (2.86, 2.16), (5.76, 2.0)):
        bigbolt(flank(z, y) + LEDGE * (.06 if y < 1.65 else .11), LEDGE, .055)
    plate(onto(rect(4.6, 3.5, 1.72, 2.0), flank), coal, .012, LEDGE, .008, 0, .11)
    for k in range(6):
        z = 4.42 - .15 * k
        plate(onto(rect(z, z - .07, 1.76, 1.96), flank), pitch, .012, LEDGE, .004, 0, .12)


def flanks_rivet():
    f = flank
    skirt()
    beam = lambda z0, z1, y0, y1, c, t: plate(onto(rect(z0, z1, y0, y1), f), c, t, X, .025)
    beam(1.8, -6.2, 3.52, 3.76, graphite, .11)
    beam(1.8, -6.2, 1.5, 1.74, graphite, .11)
    # The door: ochre, a step out of its lower corner, the mark on it.
    plate(onto([(1.74, 3.46), (-1.68, 3.46), (-1.68, 1.8), (.86, 1.8), (1.16, 2.16), (1.74, 2.16)], f), red, .1, X, .025)
    plate(onto([(1.74, 2.1), (1.2, 2.1), (.92, 1.8), (1.74, 1.8)], f), cream, .07, X, .02)
    for z, y in ((1.56, 3.28), (-1.5, 3.28), (-1.5, 1.98), (.78, 1.98)):
        bigbolt(f(z, y) + X * .1, X, .065)
    grip(f(-1.28, 2.2) + X * .09, f(-1.28, 3.1) + X * .09, X, .12, .042, coal)
    for y in (2.42, 3.08):
        cube((2.86, y, 1.7), (.16, .26, .2), coal, .03)
    # Post, then a louvre between two square lamps over an ochre block.
    for z in (-1.98, -4.86):
        beam(z + .22, z - .22, 1.5, 3.76, cream, .12)
        for y in (1.66, 2.62, 3.58):
            bigbolt(f(z, y) + X * (.12 if z > -2.5 else .06), X, .085)
    plate(onto(rect(-2.26, -4.58, 2.62, 3.46), f), coal, .03, X, .015)
    for k in range(6):
        cube((2.79, 2.7 + .136 * k, -3.42), (.07, .06, 1.34), cream, 0, turn('Z', 25))
    for z in (-2.5, -4.34):
        lamp(onto(rect(z + .17, z - .17, 2.86, 3.2), f), lamps['spare'], X, graphite, .05, .06, .03)
    plate(onto([(-2.26, 2.54), (-4.58, 2.54), (-4.58, 2.14), (-3.9, 2.14), (-3.6, 1.8), (-2.26, 1.8)], f), red, .08, X, .025)
    plate(onto([(-4.58, 2.08), (-3.96, 2.08), (-3.7, 1.8), (-4.58, 1.8)], f), graphite, .06, X, .02)
    for z, y in ((-2.42, 2.38), (-2.42, 1.96), (-4.42, 2.36)):
        bigbolt(f(z, y) + X * .07, X, .05)
    plate(onto([(-5.14, 3.46), (-6.18, 3.46), (-6.18, 1.8), (-5.5, 1.8), (-5.5, 2.2), (-5.14, 2.2)], f), red, .06, X, .02)
    # Stern block: ribbed plate and stacked square lamps.
    plate(onto(rect(-6.28, -7.84, 1.54, 3.74), f), graphite, .05, X, .025)
    for k in range(6):
        cube((2.8, 1.86 + .32 * k, -6.82), (.09, .15, .86), cream, .02)
    for y in (2.0, 2.55, 3.1):
        lamp(onto(rect(-7.4, -7.68, y, y + .28), f), amber, X, coal, .04, .04, .045)
    # Chamfer: graphite with ochre blocks let in.
    for z0, z1, c in ((1.76, .5, cream), (.42, -1.98, red), (-2.06, -4.62, cream), (-7.12, -7.68, graphite)):
        plate([slope(z0, .05), slope(z1, .05), slope(z1, .95), slope(z0, .95)], c, .1, SLOPE, .03)
    for z in (1.58, .68, .26, -1.82, -2.24, -4.44):
        for k in (.18, .82):
            bigbolt(slope(z, k) + SLOPE * .1, SLOPE, .055)
    plate([slope(1.4, .24), slope(.86, .24), slope(.86, .76), slope(1.4, .76)], red, .03, SLOPE, .02, 0, .1)
    plate([slope(-2.5, .24), slope(-4.2, .24), slope(-4.2, .76), slope(-2.5, .76)], coal, .02, SLOPE, .015, 0, .1)
    for k in range(4):
        z = -2.75 - .38 * k
        plate([slope(z, .3), slope(z - .16, .3), slope(z - .16, .7), slope(z, .7)], pitch, .012, SLOPE, .006, 0, .12)
    cube((2.77, 3.79, -2.1), (.12, .1, 8.2), coal, .02)


def nacelle_rivet():
    """A squared box in three bolted sections, one grille the width of it."""
    cx, cy = POD, PIVOT.y
    ring = lambda z, w, h, c=.13: octagon(cx, cy, w, h, c, z)
    roll([ring(-2.62, 1.66, 1.18), ring(-2.68, 1.78, 1.3), ring(-3.62, 1.78, 1.3), ring(-3.68, 1.68, 1.2)], cream, smooth=False)
    roll([ring(-3.6, 1.62, 1.14), ring(-6.8, 1.62, 1.14)], graphite, smooth=False)
    for z in (-3.86, -4.1):
        roll([ring(z, 1.6, 1.1), ring(z, 1.76, 1.28), ring(z - .12, 1.76, 1.28), ring(z - .12, 1.6, 1.1)], graphite, smooth=False)
    roll([ring(-6.72, 1.6, 1.1), ring(-6.78, 1.78, 1.3), ring(-7.62, 1.78, 1.3), ring(-7.7, 1.66, 1.18)], cream, smooth=False)
    out, top = cx + .81, cy + .57
    plate([(out, cy - .46, -4.36), (out, cy + .46, -4.36), (out, cy + .46, -6.6), (out, cy - .1, -6.6), (out, cy - .1, -6.2), (out, cy - .46, -6.2)], red, .08, X, .02)
    for z, y in ((-4.54, .3), (-4.54, -.3), (-6.42, .3), (-6.04, -.3)):
        bigbolt((out + .02, cy + y, z), X, .08)
    for s in (-1, 1):
        o = V((0, s, 0))
        y = cy + s * .57
        plate([(cx - .62, y, -4.36), (cx + .62, y, -4.36), (cx + .62, y, -6.6), (cx - .62, y, -6.6)], red if s > 0 else graphite, .075, o, .02)
        for z in (-4.56, -6.4):
            for x in (-.45, .45):
                bigbolt((cx + x, y + s * .075, z), o, .065)
        for z in (-3.0, -3.3, -7.05, -7.35):
            cube((cx, cy + s * .655, z), (1.1, .04, .13), coal)
    drum(cx - .79, PIVOT.x, .46, cream)
    for z, face in ((-2.62, 1), (-7.7, -1)):
        o = V((0, 0, face))
        add(flat(ring(z, 1.66, 1.18), o)[0], [tuple(range(8))], cream)
        spans = ((0, 1.44),) if face > 0 else ((-.39, .7), (.39, .7))
        for x, w in spans:
            mouth = octagon(cx + x, cy, w, .94, .06, z)
            rim(mouth, .07, graphite, .1, o, .02, floor=pitch)
            for k in range(6 if face > 0 else 4):
                n = 6 if face > 0 else 4
                cube((cx + x, cy - .34 + .68 * k / (n - 1), z + face * .04), (w - .16, .055, .09), cream if face > 0 else graphite, 0, turn('X', 28 * face))
            lamp([(cx + x - .2, cy + .4, z), (cx + x + .2, cy + .4, z), (cx + x + .2, cy + .455, z), (cx + x - .2, cy + .455, z)], amber, o, None, 0, .02, .1)
        for x in (-.74, .74):
            for y in (-.5, .5):
                bolts([(cx + x * .99, cy + y, z)], o, .035, steel, .02)


def roof_rivet():
    """A bolted rack of square section, two steel boxes and a long one."""
    y = ROOF[1]
    plate([(-1.75, y, 2.1), (1.75, y, 2.1), (1.75, y, -7.5), (-1.75, y, -7.5)], graphite, .1, (0, 1, 0), .03)
    for k in range(7):
        cube((0, y + .13, -5.1 - .32 * k), (2.6, .08, .16), coal, .015)
    with side():
        cube((1.5, y + .42, -1.45), (.12, .12, 6.1), coal, .02)
        for z in (1.5, -.4, -2.4, -4.4):
            cube((1.5, y + .24, z), (.12, .32, .14), coal, .02)
            bigbolt((1.56, y + .42, z), X, .055)
    for z in (1.54, -4.44):
        cube((0, y + .42, z), (3.0, .12, .12), coal, .02)
    def crate_(x, z, w, h, l, c):
        cube((x, y + .16 + h / 2, z), (w, h, l), c, .05)
        for s in (-1, 1):
            cube((x, y + .16 + h / 2, z + s * l * .32), (w + .05, h + .04, .13), graphite, .015)
            for t in (-1, 1):
                cube((x + t * (w / 2 + .02), y + .16 + h * .7, z + s * l * .12), (.06, .2, .14), handle, .015)
        cube((x, y + .16 + h * .72, z), (w + .03, .06, l + .03), coal)
    crate_(-.68, .3, 1.24, .92, 2.0, cream)
    crate_(.68, .3, 1.24, .66, 2.0, red)
    crate_(0, -2.75, 2.6, .8, 2.7, cream)
    for z in (-1.95, -3.55):
        for x in (-1.0, 1.0):
            bigbolt((x, y + .96, z + .35), (0, 1, 0), .075)


def marks_rivet():
    for s in (1, -1):
        m = lambda v: V((v.x * s, v.y, v.z))
        emblem(m(flank(.2, 2.72) + X * .1), (0, 1, 0), .78, m(X), .005)


def leg_rivet(z, lean):
    """A square box leg: ochre plate, four bolts, one thick ram on each side."""
    at, L, n = shin(z, lean)
    slab([at(-.72, -.12), at(.72, -.12), at(.72, L + .1), at(-.72, L + .1)], n, -.13, .1, graphite, .04)
    plate([at(-.56, .0, .1), at(.56, .0, .1), at(.56, L * .62, .1), at(.3, L + .02, .1), at(-.56, L + .02, .1)], red, .05, n, .02)
    for u, v in ((-.42, .13), (.42, .13), (-.42, L * .86), (.4, L * .5)):
        bigbolt(at(u, v, .15), n, .075)
    for k in range(3):
        p = lambda a, b: at(-.12 + .16 * k + a, L * .36 + b, .154)
        add(flat([p(0, .22), p(.08, .22), p(.17, 0), p(.09, 0)], n)[0], [(0, 1, 2, 3)], coal)
    for s in (-1, 1):
        tube([at(s * .86, .0, 0), at(s * .86, L * .5, 0)], .12, coal, 8, True)
        tube([at(s * .86, L * .45, 0), at(s * .86, L + .06, 0)], .075, steel, 8, True)
        cube(at(s * .86, .02), (.26, .2, .26), cream, .03, turn('Z', -45))


def stern_face_rivet(t):
    """A slatted shutter in a bolted frame, the mark on an ochre plate under it."""
    dn = -UP
    along = on_ramp(0, 0, 1) - on_ramp(0, 0, 0)
    face = lambda pts, h=0: [on_ramp(x, -t, s) + dn * h for x, s in pts]
    plate(face([(-1.66, .05), (1.66, .05), (1.66, 2.3), (1.3, 2.64), (-1.3, 2.64), (-1.66, 2.3)]), graphite, .05, dn, .03, 0)
    plate(face([(-1.12, .24), (1.12, .24), (1.12, 1.14), (-1.12, 1.14)], .05), red, .05, dn, .02)
    emblem(on_ramp(0, -t, .69) + dn * .1, along, .4, dn, .005)
    for k in range(6):
        cube(on_ramp(0, -t - .075, 1.32 + .2 * k), (2.24, .06, .12), cream, .015, LEAN)
    with side():
        for s in (.3, 1.2, 2.2):
            bigbolt(on_ramp(1.24, -t - .05, s), dn, .06)
        for s in (.42, .92, 1.42, 1.92):
            lamp(face([(1.36, s - .1), (1.58, s - .1), (1.58, s + .12), (1.36, s + .12)], .05), amber, dn, coal, .035, .035)
    lamp(face([(-.3, .1), (.3, .1), (.3, .17), (-.3, .17)], .05), amber, dn, None, 0, .02)


# ---- Lumen Instruments ----------------------------------------------------------------------------
# A light shell in fitted panels, grey ones between them and dark joints, with a teal ribbon let in.

HULLX = [(1.5, 2.81), (1.75, 2.835), (2.4, 2.87), (3.1, 2.87), (3.5, 2.85)]
OVER = [(2.77, 3.86), (2.56, 4.28), (2.24, 4.62), (1.74, 4.86), (1.0, 4.94), (0, 4.96)]
PROFILE = [V((x, y, 0)) for y, x in HULLX] + [V((x, y, 0)) for x, y in OVER]
MILES = [0.]
for _a, _b in zip(PROFILE, PROFILE[1:]):
    MILES.append(MILES[-1] + (_b - _a).length)


def bulge(y):
    for (a, x), (b, w) in zip(HULLX, HULLX[1:]):
        if y <= b:
            return x + (w - x) * max(0, y - a) / (b - a)
    return HULLX[-1][1]


def hold(z, s, h=0.):
    """The hold's shell at z, `s` metres up its section from the chine, `h` off it."""
    s = min(MILES[-1], max(0, s))
    i = max(i for i in range(len(PROFILE) - 1) if MILES[i] <= s)
    out = lambda i: (lambda d: V((d.y, -d.x, 0)).normalized())(PROFILE[min(i + 1, len(PROFILE) - 1)] - PROFILE[max(i - 1, 0)])
    k = (s - MILES[i]) / (MILES[i + 1] - MILES[i])
    return PROFILE[i].lerp(PROFILE[i + 1], k) + out(i).lerp(out(i + 1), k).normalized() * h + V((0, 0, z))


def ribbon(z):
    """Lower and upper edge of the ribbon: low at the nose, up to the belt line, straight on."""
    k = ease_((1.9 - z) / 3.6)
    thin = min(1, max(0, (6.3 - z) / 2.2))
    half = (.06 + .13 * thin) + .02 * k + .06 * math.sin(math.pi * k)
    return 1.8 + .94 * k - half, 1.8 + .94 * k + half


def girth(z):
    """The hold's section above the ribbon, for the step ahead of it."""
    return [V((bulge(y), y, z)) for y in (3.1, 3.5)] + [V((x, y, z)) for x, y in OVER]


def cheek(z, d=0.):
    """The same ahead of the hold: from the tub's edge over the ledge to the foot of the glass."""
    lo, hi = ribbon(z)
    x = side_x(z)
    k = min(1, max(0, (z - WB.z) / (WF.z - WB.z)))
    g = WB.lerp(WF, k)
    out = lambda y: .02 + .1 * math.sin(math.pi * min(1, max(0, (y - 1.38) / 1.1)))
    ys = [1.4, (1.4 + lo) / 2, lo - .03, lo, hi, hi + (2.22 - hi) * .5, 2.22, 2.28]
    return [V((x + out(y) - d, y, z)) for y in ys] + [V(((x + g.x) / 2 + .05 - d, 2.42 - .04 * k, z)), V((min(g.x - .02, x), 2.47 - .04 * k, z))]


def nose_lumen():
    """A soft muzzle: a grey instrument head behind a teal collar, a line of light on each cheek, a window of lenses."""
    rows = [(6.24, 2.25, 1.0, 2.3, 9), (6.32, 2.36, .87, 2.42, 9), (6.8, 2.24, .87, 2.4, 6.5), (7.25, 2.06, .92, 2.28, 5), (7.62, 1.84, 1.0, 2.12, 4.2), (7.88, 1.52, 1.12, 1.94, 3.6), (8.03, 1.14, 1.28, 1.76, 3.2)]

    def look(z):
        for r0, r1 in zip(rows, rows[1:]):
            if z <= r1[0]:
                k = (z - r0[0]) / (r1[0] - r0[0])
                return [a + (b - a) * k for a, b in zip(r0[1:], r1[1:])]
        return rows[-1][1:]

    def top(x, z, h=0.):
        w, a, b, p = look(z)
        return V((x, (a + b) / 2 + (b - a) / 2 * max(0, 1 - abs(x / w) ** p) ** (1 / p) + h, z))

    def flank_(z, y, h=0.):
        w, a, b, p = look(z)
        return V((w * max(0, 1 - abs((y - (a + b) / 2) / ((b - a) / 2)) ** p) ** (1 / p) + h, y, z))
    at, bands = cuts([6.24, 6.32, 6.8, 7.12, 7.62, 7.88, 8.03], [7.25])
    loops = []
    for z, d in at:
        w, a, b, p = look(z)
        loops.append(oval(0, (a + b) / 2, 2 * (w - d), b - a - 2 * d, z, 28, p))

    def paint(j, i):
        if bands[j] == 'joint' or j == 0:
            return night
        if bands[j] == 1:
            return mid
        low = math.sin(math.tau * (i + 1) / 28) < -.3
        return mid if low else red if at[j][0] >= 7.1 else shell
    skin(loops, paint, (0, 1.64), True)
    add(flat(loops[-1], (0, 0, 1))[0], [tuple(range(28))], mid)
    # The hood: one lid in the middle, a louvre to each side.
    hatch(top, -.66, .66, 6.52, 7.02, mid, 2, 2)
    # The window: dark glass right across the end, three lenses behind it.
    pill = [(x, y) for x, y in ((-.92, 1.5), (-.84, 1.42), (.84, 1.42), (.92, 1.5), (.92, 1.62), (.84, 1.7), (-.84, 1.7), (-.92, 1.62))]
    plate([(x, y, 8.0) for x, y in pill], night, .05, (0, 0, 1), .012, 0)
    plate([(x * .955, 1.56 + (y - 1.56) * .78, 8.045) for x, y in pill], lens, .01, (0, 0, 1), .004, 0)
    for x, r, c in ((-.6, .085, None), (0, .115, None), (.6, .085, None)):
        optic((x, 1.56, 8.052), (0, 0, 1), r, c)
    for x in (-.32, .32):
        lamp([(x - .09, 1.545, 8.056), (x + .09, 1.545, 8.056), (x + .09, 1.575, 8.056), (x - .09, 1.575, 8.056)], cyan, (0, 0, 1), None, 0, .004)
    with side():
        louvre(top, .95, 1.5, 6.55, 7.0, 4)
        # The ribbon runs out on the muzzle, a flush lens under it.
        drape(flank_, span(6.33, 7.11, 2), [1.74, 1.86], red, .012)
        drape(flank_, span(6.33, 7.11, 2), [1.71, 1.74], night, .012)
        optic(flank_(6.66, 1.36, .004), (1, 0, .2), .1)
        for k in range(4):
            drape(flank_, [6.86 + .06 * k, 6.89 + .06 * k], [1.98, 2.08], slate, .012)

        def face(x, y):
            for (z0, w0, a0, b0, p0), (z1, w1, a1, b1, p1) in zip(rows[1:], rows[2:]):
                def r(k):
                    w, a, b, p = (u + (v - u) * k for u, v in ((w0, w1), (a0, a1), (b0, b1), (p0, p1)))
                    return (abs(x) / w) ** p + (abs(y - (a + b) / 2) / ((b - a) / 2)) ** p
                if r(1) >= 1:
                    lo, hi = 0, 1
                    for _ in range(24):
                        k = (lo + hi) / 2
                        if r(k) >= 1:
                            hi = k
                        else:
                            lo = k
                    return V((x, y, z0 + (z1 - z0) * hi))
            return V((x, y, rows[-1][0]))
        line = [(1.24 + .085 * k, 1.58 + .033 * k) for k in range(10)]
        for w, c, d in ((.125, night, .014), (.042, lamps['port'], .024)):
            for (x0, y0), (x1, y1) in zip(line, line[1:]):
                pts = [face(x0, y0 - w), face(x1, y1 - w), face(x1, y1 + w), face(x0, y0 + w)]
                n = normal_of(pts, (.4, .1, 1))
                a, b, e, g = [p + n * d for p in pts]
                tri(a, b, e, c, n)
                tri(a, e, g, c, n)
        # The intake under them.
        line = [(0, 1.27), (.4, 1.275), (.8, 1.29), (1.1, 1.32)]
        for w, c, d in ((.055, night, .02), (.012, mid, .03)):
            for (x0, y0), (x1, y1) in zip(line, line[1:]):
                pts = [face(x0, y0 - w), face(x1, y1 - w), face(x1, y1 + w), face(x0, y0 + w)]
                n = normal_of(pts, (.2, 0, 1))
                quad(*[p + n * d for p in pts], c, n)
        cube((.62, 1.05, 7.86), (.16, .16, .24), slate, .03)
        rail([V((.62, .9 + .12 * math.cos(k * math.tau / 8), 7.94 + .1 * math.sin(k * math.tau / 8))) for k in range(8)], .03, handle)


def visor_lumen():
    """The brow, one curve from the glass to the shell of the hold, dark where it meets the glass and down its middle."""
    rows = []
    across = (-1, -.9, -.72, -.42, -.38, .38, .42, .72, .9, 1)
    for z, half, y0, h in ((4.86, 1.5, 4.12, .02), (4.8, 1.58, 4.14, .1), (4.55, 1.68, 4.17, .2), (4.45, 1.7, 4.185, .235), (4.1, 1.8, 4.24, .33), (3.5, 1.9, 4.33, .46), (2.92, 1.928, 4.404, .533), (2.7, 1.96, 4.42, .3)):
        rows.append([V((half * a, y0 + h * (1 - abs(a) ** 3.2) - (.03 if abs(a) < .4 and 2.9 < z < 4.5 else 0), z)) for a in across])
    skin(rows, lambda j, i: night if j < 2 or j == 6 or i in (3, 5) and j > 2 or j == 2 and i == 4 else (lens if j < 5 else mid) if i == 4 else red if j == 2 else shell, (0, 3))
    for a, b in zip(rows, rows[1:]):        # its underside, edge on edge
        quad(a[0], a[-1], b[-1], b[0], night, (0, -1, 0))
    cube((0, 4.15, 4.83), (2.5, .07, .06), night)
    lamp([(-.9, 4.135, 4.862), (.9, 4.135, 4.862), (.9, 4.165, 4.862), (-.9, 4.165, 4.862)], cyan, (0, 0, 1), None)


def truss_lumen():
    """No bracing to see: the shell runs from the glass over the step in one skin."""
    back = [V((2.78, 2.3, 2.36)), V((2.88, 2.9, 2.36))] + girth(2.36)
    # The greenhouse's rear edge, cut into as many points.
    path = [V((WB.x + .06, WB.y - .08, WB.z)), WQ + SIDEWAYS * .05, V((0, 4.9, WQ.z))]
    m = len(back)
    front = []
    for i in range(m):
        k = i / (m - 1) * 1.0
        front.append(path[0].lerp(path[1], min(1, k / .58)) if k < .58 else V((path[1].x * (1 - (k - .58) / .42), path[1].y + .5 * (1 - max(0, 1 - (k - .58) / .42) ** 3.2), path[1].z)))
    for p in front[:5]:         # tucked under the edge of the glass's plate
        p.x, p.z = pane(3.05, p.y).x - .02, 3.05
    mid_ = [a.lerp(b, .5) + V((a.x + b.x, 0, 0)).normalized() * (.13 if i else .03) + V((0, .04, 0)) for i, (a, b) in enumerate(zip(front, back))]
    hem = [a.lerp(b, .3) for a, b in zip(front, mid_)]
    part_ = lambda k, d=0.: [a.lerp(b, k) - V((b.x, b.y - 3, 0)).normalized() * d for a, b in zip(mid_, back)]
    skin([front, hem, mid_, part_(.3), part_(.34, .03), part_(.4, .03), part_(.44), back], lambda j, i: night if j == 0 or 3 <= j <= 5 else shell, (0, 3))

    def step(u, v, h=0.):
        """The step's front half: u from the hem to the joint, v up its points."""
        i = min(m - 2, int(v))
        a, b = (hem[n].lerp(mid_[n], u * 2) if u < .5 else mid_[n].lerp(part_(.3)[n], u * 2 - 1) for n in (i, i + 1))
        p = a.lerp(b, v - i)
        return p + V((p.x, p.y - 3, 0)).normalized() * h
    # Behind the notch between the pane's top corner and the step.
    quad((1.2, 3.95, 2.92), (1.96, 3.95, 2.92), (1.74, 4.42, 2.92), (1.2, 4.42, 2.92), night, (0, 0, 1))
    # A post on the window's rear edge: the bulkhead's rim stands a little out of the pane there.
    stroke([pane(3.15, 3.06), pane(3.15, 4.3)], .13, slate, .07, SIDEWAYS, .015)
    for k in range(4):          # a rule of four strokes, as on the hold
        drape(step, [.2, .5, .85], [1.5 + .26 * k, 1.6 + .26 * k], slate, .015)
    at, bands = cuts([6.32, 5.9, 5.2, 4.4, 3.6, 3.0, 2.42], [5.55, 3.3])
    skin([cheek(z, d) for z, d in at], lambda j, i: night if bands[j] == 'joint' or i in (2, 6) else red if i == 3 else mid if i < 2 else slate if i > 6 else shell, (0, 1.6))
    skin([cheek(2.42), cheek(2.3)], lambda j, i: night, (0, 1.6))
    on = lambda z, y, h=0.: V((side_x(z) + .02 + .1 * math.sin(math.pi * (y - 1.38) / 1.1) + h, y, z))
    louvre(on, 5.2, 4.55, 2.02, 2.17, 2)
    for k in range(9):
        drape(on, [4.2 - .08 * k, 4.18 - .08 * k], [2.06, 2.16 if k % 4 else 2.2], slate, .012)


def flanks_lumen():
    low = lambda y: MILES[1] * (y - 1.5) / .25 if y < 1.75 else y - 1.5       # near enough: it stands almost upright
    joints = [1.74, -1.8, -5.3, -6.75]
    at, bands = cuts([2.36, 1.9, 1.3, .7, .1, -.5, -1.1, -1.7, -2.6, -4.2, -5.8, -7.4, -7.72], joints)
    top = [low(3.62), MILES[9] - .16]
    over, hoops = cuts([low(3.4)] + [MILES[k] for k in range(5, len(MILES))], top)

    def row(z, d):
        lo, hi = ribbon(z)
        s = [(0, 0), (low((1.5 + lo) / 2), 0), (low(lo) - .045, 0), (low(lo) - .03, .03), (low(lo) - .01, .03), (low(lo), 0), (low(hi), 0), (low(hi + (3.4 - hi) * .5), 0)] + over
        return [hold(z, a, -max(d, e)) for a, e in s]
    lower = ['low', 'low', 'joint', 'joint', 'joint', 'wave', 'side', 'side'] + ['joint' if h == 'joint' else ('side', 'slope', 'spine')[h] for h in hoops]

    def paint(j, i):
        r, c = bands[j], lower[i]
        if r == 'joint' or c == 'joint':
            return night
        if c == 'wave':
            return red
        if c in ('low', 'spine') or r == 4 or c == 'slope' and r in (0, 3) or c == 'side' and r == 0:
            return mid
        return shell
    skin([row(z, d) for z, d in at], paint, (0, 3))
    skin([[p - V((p.x, p.y - 3, 0)).normalized() * .1 + V((0, 0, .06)) for p in row(2.36, 0)], row(2.36, 0)], lambda j, i: night, (0, 3))
    skin([row(-7.72, 0), [p - V((p.x, p.y - 3, 0)).normalized() * .1 - V((0, 0, .12)) for p in row(-7.72, 0)]], lambda j, i: slate, (0, 3))
    skirt()
    on = lambda z, y, h=.0: V((bulge(y) + h, y, z))

    def seam(pts, w=.026, c=night, h=.012):
        """A line on the shell, bent with it."""
        for (z0, y0), (z1, y1) in zip(pts, pts[1:]):
            if abs(z1 - z0) > abs(y1 - y0):
                quad(on(z0, y0 - w, h), on(z1, y1 - w, h), on(z1, y1 + w, h), on(z0, y0 + w, h), c, X)
            else:
                quad(on(z0 - w, y0, h), on(z0 + w, y0, h), on(z1 + w, y1, h), on(z1 - w, y1, h), c, X)
    # The door is only its outline, round at the corners.
    q = 2 ** -.5
    loop = [(1.5, 2.0), (1.5, 3.12), (1.5 - .3 * (1 - q), 3.42 - .3 * (1 - q)), (1.2, 3.42), (-1.3, 3.42), (-1.6 + .3 * (1 - q), 3.42 - .3 * (1 - q)), (-1.6, 3.12), (-1.6, 2.4), (-1.6, 1.95),
            (-1.6 + .3 * (1 - q), 1.65 + .3 * (1 - q)), (-1.3, 1.65), (1.2, 1.65), (1.5 - .3 * (1 - q), 1.65 + .3 * (1 - q)), (1.5, 2.0)]
    seam(loop)
    # Its latch in a dark cup, and a porthole.
    plate([on(z, y, .004) for z, y in rect(-1.08, -1.46, 3.06, 3.24, .05)], night, .012, X, .006)
    plate([on(z, y, .014) for z, y in rect(-1.14, -1.4, 3.125, 3.175, 0)], red, .012, X, .004)
    optic(on(1.02, 2.98), X, .19)
    # One long window, lamps in it, and a scale under it.
    pill = lambda z0, z1, y, r: [(z0 - r + r * math.sin(a), y + r * math.cos(a)) for a in [math.pi * k / 5 for k in range(6)]] + [(z1 + r - r * math.sin(a), y - r * math.cos(a)) for a in [math.pi * k / 5 for k in range(6)]]
    plate([on(z, y, -.004) for z, y in pill(-2.0, -5.1, 3.24, .17)], lens, .025, X, .012)
    for z in (-2.5, -3.25, -4.0, -4.62):
        lamp([V((2.892 - .012, y, a)) for a, y in pill(z + .24, z - .24, 3.24, .045)], cyan, X, None, 0, .008)
    for k in range(25):
        drape(on, [-2.1 - .12 * k, -2.125 - .12 * k], [2.99 - (.06 if k % 4 else .1), 2.99], slate, .012)
    # Below the ribbon: a lid, a louvre, small print.
    hatch(on, -2.15, -3.05, 1.86, 2.34, mid, 1, 2)
    hatch(on, -3.2, -3.85, 1.86, 2.34, mid, 1, 2)
    louvre(on, -5.5, -6.55, 1.78, 2.36, 6)
    for k in range(3):
        drape(on, [-4.1, -4.75 + .16 * k], [2.24 - .1 * k, 2.28 - .1 * k], shell, .012)
    # On the chamfer: lids ahead of the pod's root and behind the brow.
    hatch(hold, -2.1, -3.3, low(3.62) + .16, low(3.62) + .72, shell, 1, 4)
    louvre(hold, 1.5, .3, low(3.62) + .3, low(3.62) + .62, 3)
    # On the spine, behind the fairing.
    louvre(lambda s, z, h=0.: hold(z, s, h), MILES[9] + .1, MILES[9] + .7, -5.45, -6.6, 5)
    # Lenses in the joint band ahead of the door.
    for y in (2.72, 3.08):
        optic(on(2.05, y), X, .1)
    # Slim lamps in dark beds, low on the shell and by the stern.
    for z in (.4, -2.4, -4.6):
        lamp([on(a, y) for a, y in rect(z + .46, z - .46, 1.515, 1.645)], cyan, X, night, .035, .02)
    lamp([on(a, y, -.004) for a, y in rect(-7.14, -7.32, 2.94, 3.44)], cyan, X, night, .05, .02)


def pylon_lumen():
    _, y, z = PIVOT
    cube((2.4, y, z), (.8, .8, 1.9), mid, .16, None, 2, True)
    drum(2.78, 2.87, .5, night)
    drum(2.86, 3.1, .3, steel)


def nacelle_lumen():
    """A pebble in three sleeves: grey collar, light body with a teal ring, grey tail; two round nozzles."""
    cx, cy = POD, PIVOT.y
    rows = [(-2.62, 1.6, 1.13), (-2.86, 1.73, 1.25), (-3.2, 1.78, 1.3), (-6.7, 1.78, 1.3), (-7.2, 1.71, 1.23), (-7.55, 1.55, 1.07), (-7.7, 1.36, .88)]

    def size(z):
        for (z0, w0, h0), (z1, w1, h1) in zip(rows, rows[1:]):
            if z >= z1:
                k = (z - z0) / (z1 - z0)
                return w0 + (w1 - w0) * k, h0 + (h1 - h0) * k
        return rows[-1][1:]

    def body(z, a, h=0.):
        """`a` degrees from straight out, upward."""
        w, t = size(z)
        f = lambda c: math.copysign(abs(c) ** (2 / 3), c)
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        n = V((math.copysign(abs(f(c)) ** 2, c) / w, math.copysign(abs(f(s)) ** 2, s) / t, 0)).normalized()
        return V((cx + w / 2 * f(c), cy + t / 2 * f(s), z)) + n * h
    ring = lambda z, w, h: oval(cx, cy, w, h, z, 20, 3.)
    at, bands = cuts([-2.62, -2.86, -3.2, -4.4, -4.72, -7.2, -7.55, -7.7], [-3.42, -6.35])
    loops = [ring(-2.86, 1.24, .8), ring(-2.6, 1.36, .9), ring(-2.54, 1.46, 1.0)]
    skins = [loops[2]] + [ring(z, size(z)[0] - 2 * d, size(z)[1] - 2 * d) for z, d in at]
    def paint(j, i):
        if j < 2 or bands[j - 1] == 'joint':
            return night if j else slate
        return red if at[j - 1][0] == -4.4 else shell if bands[j - 1] == 1 else mid
    skin(skins, paint, (cx, cy), True)
    add(flat(skins[-1], (0, 0, -1))[0], [tuple(range(20))], night)
    skin([loops[2], loops[1], loops[0]], lambda j, i: night, (cx, cy), True)
    for f in list(bm.faces)[-40:]:
        c = f.calc_center_median()
        f.normal_update()
        if f.normal.dot(V((cx - c.x, cy - c.y, .2))) < 0:
            f.normal_flip()
    add(flat(loops[0], (0, 0, 1))[0], [tuple(range(20))], pitch)
    for k in range(5):
        cube((cx, cy - .28 + .14 * k, -2.78), (1.3 if 0 < k < 4 else 1.1, .03, .12), mid)
    drum(cx - .8, PIVOT.x, .42, slate)
    out = cx + .89
    lamp([(out, cy - .09, -4.98), (out, cy + .09, -4.98), (out, cy + .09, -6.12), (out, cy - .09, -6.12)], cyan, X, night, .045, .02)
    # Lids and louvres, for when it stands upright and shows its belly and its back.
    hatch(body, -5.0, -6.1, 40, 62, shell, 1, 3)
    hatch(body, -5.0, -6.1, -40, -62, shell, 1, 3)
    for a in (90, 270):
        louvre(lambda z, x, h=0.: V((cx + x, cy + (.65 + h) * (1 if a == 90 else -1), z)), -5.0, -5.75, -.3, .3, 5)
        for k in range(3):
            c = -3.7 - .22 * k
            drape(lambda z, x, h=0.: V((cx + x, cy + (.65 + h) * (1 if a == 90 else -1), z)), [c, c - .07], [-.3, .3], slate, .012)
    for s in (-1, 1):
        c = cx + s * .33
        loop = lambda r, z: [V((c + r * math.cos(k * math.tau / 14), cy + r * math.sin(k * math.tau / 14), z)) for k in range(14)]
        roll([loop(.31, -7.66), loop(.31, -7.8), loop(.27, -7.82)], slate, smooth=True)
        roll([loop(.27, -7.82), loop(.22, -7.6)], night, smooth=True)
        for f in list(bm.faces)[-14:]:
            f.normal_flip()
        add(flat(loop(.22, -7.6), (0, 0, -1))[0], [tuple(range(14))], pitch)
        for q in bow(.12, .16, 0, 360, 10):
            add(flat([(c + a, cy + b, -7.61) for a, b in q], (0, 0, -1))[0], [(0, 1, 2, 3)], cyan)


def roof_lumen():
    """A long fairing with an instrument dome: Lumen carries sensors, not freight."""
    y = 4.86
    shape_ = ((1.55, .3, .02), (1.3, .62, .2), (.7, .9, .42), (-.4, 1.06, .56), (-2.0, 1.1, .56), (-3.6, .95, .4), (-4.8, .62, .16), (-5.2, .3, .0))

    def hump(z, a, h=0.):
        """`a` degrees from the right, over the top."""
        for (z0, w0, t0), (z1, w1, t1) in zip(shape_, shape_[1:]):
            if z >= z1:
                break
        k = (z - z0) / (z1 - z0)
        half, tall, a = w0 + (w1 - w0) * k, t0 + (t1 - t0) * k, math.radians(a)
        p = V((half * math.copysign(abs(math.cos(a)) ** .75, math.cos(a)), y + tall * math.sin(a) ** .8 if 1e-6 < a < math.pi - 1e-6 else y - .05, z))
        return p + V((math.cos(a) * tall, math.sin(a) * half, 0)).normalized() * h if h else p
    at, bands = cuts([1.55, 1.3, .7, -.1, -.3, -.4, -2.0, -3.6, -4.8, -5.2], [.45, -2.35, -3.9])
    band = lambda j: -.12 < at[j][0] < -.08
    skin([[hump(z, 18. * k, -d) for k in range(11)] for z, d in at],
         lambda j, i: night if bands[j] == 'joint' or band(j) else mid if bands[j] in (0, 3) else shell, (0, 4))
    for a in (36, 58, 122, 144):         # eyes in the dark band
        lamp([hump(-.2 + b, a + c, .004) for b, c in ((.045, -7), (.045, 7), (-.045, 7), (-.045, -7))], cyan, hump(-.2, a, 1) - hump(-.2, a), None, 0, .008)
    # The dome on its collar.
    disc = lambda r, h, m=16: [V((r * math.cos(k * math.tau / m), y + .5 + h, -1.25 + r * math.sin(k * math.tau / m))) for k in range(m)]
    roll([disc(.74, -.04), disc(.72, .1), disc(.62, .12)], slate, (None, None), False)
    roll([disc(.62, .08), disc(.56, .08), disc(.52, .12)], night, (None, None), False)
    roll([disc(r, h) for r, h in ((.52, .06), (.52, .15), (.46, .3), (.3, .43), (.1, .49))], lens, (None, lens), True, {0: red})
    for k in range(8):
        a = math.tau * (k + .5) / 8
        o, t = V((math.cos(a), 0, math.sin(a))), V((-math.sin(a), 0, math.cos(a)))
        c = V((0, y + .54, -1.25)) + o * .715
        lamp([c + t * u + V((0, v, 0)) for u, v in ((-.08, -.018), (.08, -.018), (.08, .018), (-.08, .018))], cyan, o, None, 0, .012)
    louvre(hump, -2.55, -3.6, 62, 118, 5, 2)
    with side():
        hatch(hump, -2.55, -3.6, 22, 50, shell, 2, 2)
        hatch(hump, .3, .02, 25, 60, mid, 1, 2)
        tube([(.62, y + .3, -3.4), (.62, y + 1.0, -3.55)], .02, steel, 6)


def marks_lumen():
    for s in (1, -1):
        m = lambda v: V((v.x * s, v.y, v.z))
        emblem(m(V((2.87, 2.92, -.35))), (0, 1, 0), .56, m(X), .02)


def leg_lumen(z, lean):
    """One smooth fairing, wide at the hip, a teal cuff round it."""
    at, L, n = shin(z, lean)
    rows = []
    for v, w, h in ((-.12, .62, .1), (.05, .82, .17), (L * .16, .815, .176), (L * .3, .81, .182), (L * .8, .62, .16), (L + .1, .56, .13)):
        rows.append([at(w * math.copysign(abs(math.cos(a)) ** .6, math.cos(a)), v, h * math.copysign(abs(math.sin(a)) ** .7, math.sin(a))) for a in [math.tau * (k + .5) / 16 for k in range(16)]])
    roll(rows, shell, (night, night), True, {0: slate, 1: mid, 2: red, 4: slate})
    lamp([at(-.42, L * .52, .187), at(.42, L * .52, .187), at(.4, L * .7, .182), at(-.4, L * .7, .182)], cyan, n, night, .045, .02)
    for s in (-1, 1):
        tube([at(s * .84, .16, -.02), at(s * .72, L + .02, -.02)], .05, steel, 8, True)


def stern_face_lumen(t):
    """One pressed oval with the arcs, a ring of light round it."""
    dn = -UP
    along = on_ramp(0, 0, 1) - on_ramp(0, 0, 0)
    face = lambda pts, h=0: [on_ramp(x, -t, s) + dn * h for x, s in pts]
    plate(face([(-1.66, .05), (1.66, .05), (1.66, 2.2), (1.2, 2.64), (-1.2, 2.64), (-1.66, 2.2)]), mid, .05, dn, .03, 0)
    egg = lambda k: [(p.x * k, 1.34 + p.y * k) for p in oval(0, 0, 2.5, 2.2, 0, 24, 4.)]
    plate(face(egg(1), .05), night, .015, dn, .01, 0)
    plate(face(egg(.955), .065), shell, .03, dn, .025, 0)
    emblem(on_ramp(0, -t, 1.5) + dn * .095, along, .7, dn, .005)
    for q in ([(-.9, .62), (.9, .62), (.9, .82), (-.9, .82)],):
        plate(face(q, .095), red, .012, dn, .01)
    with side():
        lamp(face([(1.38, .46), (1.51, .46), (1.51, 2.09), (1.38, 2.09)], .05), cyan, dn, night, .04, .03)
    lamp(face([(-.34, .07), (.34, .07), (.34, .18), (-.34, .18)], .05), cyan, dn, night, .03, .02)


# ---- assembly -------------------------------------------------------------------------------
with node('hull'):
    hull_shell()
    glazing(1, cream if MAKER == 'switchback' else night if MAKER == 'lumen' else graphite)
    part('nose')()
    part('visor')()
    with side():
        part('truss')()
        part('flanks')()
        part('pylon')()
    part('roof')()
    aft_ring()
    underside()
    if MAKER != 'switchback':
        part('marks')()
HINGE = (0, 1.4, -7.6)
FOLD = on_ramp(0, LIFT, MAIN)
with node('ramp', HINGE):
    ramp()
with node('lip', FOLD, 'ramp'):
    lip()
for s, name in ((1, 'rail.l'), (-1, 'rail.r')):
    with node(name, on_ramp(1.6 * s, .05, 0), 'ramp'):
        ramp_rail(s)
for flip, name in ((False, 'l'), (True, 'r')):
    m = -1 if flip else 1
    with node('nacelle.' + name, (PIVOT.x * m, PIVOT.y, PIVOT.z)):
        with placed((0, 0, 0), 0, flip):
            part('nacelle')()
    with node('gear.' + name, (HIP[0] * m, HIP[1], 0)):
        with placed((0, 0, 0), 0, flip):
            for z, lean in zip(LEGS, (1, -1)):
                part('leg')(z, lean)
    with node('foot.' + name, (ANKLE[0] * m, ANKLE[1], 0), 'gear.' + name):
        with placed((0, 0, 0), 0, flip):
            for z, lean in zip(LEGS, (1, -1)):
                foot(z, lean)
with node('cabin', cabin=True):
    liner()
    stern()
    deck()
    bulkhead()
    crew_gate()
    bench()
    lockers()
    rack()
    cockpit()
    glazing(-1, cream if MAKER != 'rivet' else graphite)
    dash()
    crew_seats()
for n, s in enumerate((1, -1)):
    with node('yoke.%d' % n, held(s)(0, 0, 0), cabin=True):
        yoke(s)
    with node('screen.%d' % n, (CREW[n], *CONSOLE), cabin=True):
        instruments(s)
    with node('hud.%d' % n, (CREW[n], HUD.y, HUD.z), cabin=True):
        head_up(s)
    leans.update({'yoke.%d' % n: YOKE, 'screen.%d' % n: 20})
for k in range(6):
    z, tier = CASES[k]
    with node('case.%d' % k, (-1.475, (FLOOR + .035, 2.548)[tier], z), cabin=True):
        case(k)
def tilt_room():
    """Nothing but the shaft may stand between a pod's inner wall and its outer one, within its sweep."""
    pods = {k for k, (n, _, _) in enumerate(nodes, 1) if n.startswith('nacelle')}
    swept = {v for f in bm.faces if f[owner] in pods for v in f.verts}
    inner = min(abs(v.co.x) for v in swept)
    away = lambda v: math.hypot(v.co.y - PIVOT.y, v.co.z - PIVOT.z)
    reach, low = max(map(away, swept)), PIVOT.y - max(away(v) for v in swept if v.co.z < PIVOT.z)
    for f in bm.faces:
        for v in f.verts if f[owner] not in pods else ():
            if v.co.y > low and abs(v.co.x) > inner - .02 and .31 < away(v) < reach:
                raise SystemExit('SHUTTLE error: node %s reaches into the pod at %s' % (nodes[f[owner] - 1][0], v.co))
    print('SHUTTLE pods: inner wall %.2f, lowest while turning %.2f, upright %.2f' % (
        inner, low, PIVOT.y - max(PIVOT.z - v.co.z for v in swept)))


if MAKER == 'lumen':        # the shared parts of its outside, in its own three values
    swap = {order.index(a): order.index(b) for a, b in ((cream, shell), (graphite, slate), (coal, night))}
    for f in bm.faces:
        if not f[book]:
            f.material_index = swap.get(f.material_index, f.material_index)

tilt_room()
if OPERATOR:
    with node('mark.faction'):
        operator()
ENGINES = [V((s * (POD + t * .39), PIVOT.y, -7.78)) for s in (1, -1) for t in (1, -1)]


# ---- finishing ------------------------------------------------------------------------------
def buried(f):
    """What lies against the floor, the walls or the ceiling: another node, or nothing, covers it."""
    name, pivot, _ = nodes[f[owner] - 1]
    n, c = f.normal, f.calc_center_median()
    if name.startswith('case'):
        return n.x < -.4 and c.x < -1.88 or n.y < -.4 and c.y < pivot.y + .08
    return name == 'cabin' and (n.y < -.5 and c.y < 1.47 or n.y > .5 and c.y > 4.1 or n.x * c.x > 0 and abs(n.x) > .5 and abs(c.x) > 1.9 and c.z < 2.8)


def density(name, b, at, ny, area):
    """The texels go to what is seen from near."""
    if b == 0:
        k = 1. if at.y > 3.4 and abs(at.x) > 2.85 else .3 if ny < -.7 else .55 if at.y > 4.7 and ny > .7 else 1.
    else:
        k = .45 if ny < -.9 and at.y < 3 else .75 if at.y > 4.05 else 1.
        if abs(at.x) > 1.93 and at.y < 2.4:
            k *= .6
        if at.z > 3 and at.y < 2:
            k *= .7
        if ny > -.5 and at.x < -1.8:
            k *= .5         # behind the freight
    if name.startswith('yoke'):
        return 3.           # held in both hands
    return k * .8 if area < .004 else k


def shut(obj):
    """A pose: the lip folded and the ramp raised in the unwrapped mesh."""
    @contextmanager
    def pose():
        mesh = obj.data
        names = [n for n, _, _ in nodes]
        part = {}
        for p in mesh.polygons:
            for i in p.vertices:
                part[i] = names[mesh.attributes['owner'].data[p.index].value - 1]
        keep = {i: mesh.vertices[i].co.copy() for i, n in part.items() if n in ('ramp', 'lip', 'rail.l', 'rail.r')}
        raise_, fold = turn('X', 90 + math.degrees(TILT)), turn('X', 180)
        for i, co in keep.items():
            if part[i] == 'lip':
                co = fold @ (co - FOLD) + FOLD
            if part[i].startswith('rail'):
                continue        # they lie flat under the lip
            mesh.vertices[i].co = raise_ @ (co - V(HINGE)) + V(HINGE)
        mesh.update()
        yield
        for i, co in keep.items():
            mesh.vertices[i].co = co
        mesh.update()
    return pose


def animate(o):
    long = on_ramp(0, 0, 1) - on_ramp(0, 0, 0)
    clip('ramp', 3, [
        (o['rail.l'], long, -90, 0, .75), (o['rail.r'], long, 90, 0, .75),
        (o['lip'], (1, 0, 0), 180, .35, 1.6),
        (o['ramp'], (1, 0, 0), 90 + math.degrees(TILT), 1.0, 3)])
    fold = 180 + math.degrees(math.atan2(SHIN.y, SHIN.x))
    clip('gear', 2.5, [
        (o['gear.l'], (0, 0, 1), -fold, 0, 2.5), (o['foot.l'], (0, 0, 1), fold, 0, 2.5),
        (o['gear.r'], (0, 0, 1), fold, 0, 2.5), (o['foot.r'], (0, 0, 1), -fold, 0, 2.5)])


def deliver(objects):
    for i, at in enumerate(ENGINES):
        e = bpy.data.objects.new('engine.%d' % i, None)
        bpy.context.collection.objects.link(e)
        pod = 'nacelle.' + 'lr'[i // 2]
        e.parent = objects[pod]     # unturned, as the ship: -Z ahead, exhaust along +Z
        e.location = TURN @ (at - dict((n, p) for n, p, _ in nodes)[pod])
    for n in range(2):              # hands: the right one on `grip`, the left one on `fore`
        for name, a in (('grip', HORN), ('fore', -HORN)):
            e = bpy.data.objects.new('%s.%d' % (name, n), None)
            bpy.context.collection.objects.link(e)
            e.parent = objects['yoke.%d' % n]
            e.location = (a, 0, RISE)
    animate(objects)
    path = write_glb(KEY)
    tris = sum(len(o.data.polygons) for o in objects.values())
    who = {'default': 'The utility shuttle as it comes, of no maker and no faction.',
           'switchback': 'The utility shuttle by the Switchback Cooperative, flown for the Kiln League.',
           'rivet': 'The utility shuttle by Rivet Works, flown for the Breakwater Compact.',
           'lumen': 'The utility shuttle by Lumen Instruments, flown for the Canopy Assembly.'}[MAKER]
    row = dict(id='ship.' + KEY.replace('_', '.'), file='ships/' + KEY + '.glb', tris=tris, license='CC0', source='tools/bpy/switchback.py',
               description=who + ' Flown by a crew (docs/SHUTTLE.md). -Z forward, origin on the '
                           'ground. Modelled inside and out. Nodes: yoke.n, grip.n, fore.n, screen.n and hud.n (n 0 the pilot, 1 the copilot), case.0 to case.5 (freight, lower tier first, from the ramp forward), '
                           'engine.0 to engine.3 at the exhausts, in nacelle.l and nacelle.r, which the client turns +90 degrees '
                           'about their own X to point them down' + (', mark.faction with the operator\'s mark' if OPERATOR else '') +
                           '. Clips: ramp (down to shut), gear (down to up); they move different nodes. '
                           'Paint, wear and the light of the cabin lamps are baked.',
               author='Space Adventure', pbr=True)
    write_row(row)
    print('SHUTTLE', MAKER, tris, 'triangles', path.stat().st_size // 1024, 'KB')


lip_ = [n for n, _, _ in nodes].index('lip') + 1
finish_craft(KEY, 'Shuttle', deliver, page_uv, density, ('cabin', 'case', 'yoke'), buried, aside=('nacelle',), turns=('yoke',),
             shows=lambda f: f[owner] == lip_ and f.normal.dot(UP) < -.3, shut=shut)
