"""The freight truck (vehicle.truck.neutral.v1, docs/VEHICLES.md): six wheels, a cab for two, a
container, and behind it an open bed for the cases of its hold, of no maker and no faction. The node `load`
is the middle of that bed's front edge: the client puts one freight case (freight.py) there for each in the
hold, 6 across, 4 rows and 4 high (client/godot/Game/VehicleLoad.cs), so what stands on the bed keeps clear
of x = -1.23..1.23 and of z = LOAD..LOAD - 2.44.

    LD_LIBRARY_PATH=/usr/lib/wsl/lib blender -b --factory-startup --python-exit-code 1 \
        --python art/tools/bpy/truck.py -- [--draft] [--fast] [--blend /absolute/Truck.blend]

Built with craft.py, in its frame: +X to the left of who looks ahead, +Y up, +Z ahead, origin on
the ground under the middle. 8.0 m long, 2.8 m wide, 3.2 m high. The row in
server/data/vehicles.json has its hull; the seats and the eye are the same numbers there.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from craft import *  # noqa: E402,F403  (empties the scene)

AXLES = [2.5, -1.7, -3.0]
RADIUS, TYRE, TRACK = .54, .4, 1.17
EYE = V((.55, 2.4, 2.75))
FLOOR = 1.15
BED = 1.26
LOAD = -1.38                     # the open bed's front edge
BELT, EAVE = 2.0, 3.0            # where the glass begins and ends
FRONT, SIDE, BACK = 3.9, 1.36, 1.78


def cab(sign=1, d=0.):
    """The corners of the cab's upper half on the left, `d` inside the skin."""
    return dict(
        fb=V((1.1 - d * .6, BELT, FRONT - d)), ft=V((1.0 - d * .6, EAVE - d, 3.56 - d)),        # front plane
        sb=V((SIDE - d, BELT, 3.56 - d * .6)), st=V((1.24 - d, EAVE - d, 3.24 - d * .6)),        # side plane
        rb=V((SIDE - d, BELT, BACK + d)), rt=V((1.24 - d, EAVE - d, BACK + d)))


def flank_out(c):
    return (c['sb'] - c['rb']).cross(c['rt'] - c['rb']).normalized() * -1


def on_flank(c, z, y):
    """A point of the sloping side plane."""
    k = (y - BELT) / (c['rt'].y - BELT)
    return V((c['rb'].x + (c['rt'].x - c['rb'].x) * k, y, z))


SIDE_WINDOW = [(3.3, 2.1), (2.02, 2.1), (2.02, 2.86), (3.08, 2.86)]


def greenhouse(sign, skin, frame, d=0.):
    """Everything over the belt, seen from outside (1) or inside (-1)."""
    c = cab(d=d)
    n_front = V((0, .36, 1)).normalized()
    m = lambda p: V((-p.x, p.y, p.z))
    # The windscreen: two panes in one frame.
    outer = [m(c['fb']), c['fb'], c['ft'], m(c['ft'])]
    pts, n = flat(outer, n_front)
    inner = shrink(pts, n, .09)
    around(pts, inner, frame, n * sign)
    rim(inner, .035, coal, .03, n * sign, .008, 0)
    if sign > 0:
        add([p - n * .012 for p in inner], [(0, 1, 2, 3)], glass)
    lo, hi = (inner[0] + inner[1]) / 2, (inner[2] + inner[3]) / 2
    stroke([V((0, min(p.y for p in inner), lo.z)), V((0, max(p.y for p in inner), hi.z))], .06, coal, .04, n * sign)
    with side():
        # A quarter light in the corner, or the driver would not see who comes from there.
        corner, look = flat([c['fb'], c['sb'], c['st'], c['ft']], V((1, .2, 1)))
        light = shrink(corner, look, .075)
        around(corner, light, frame, look * sign)
        rim(light, .025, coal, .025, look * sign, .008)
        if sign > 0:
            add([p - look * .012 for p in light], [(0, 1, 2, 3)], glass)
        out = flank_out(c)
        out = out if out.x > 0 else -out
        window = [on_flank(c, z, y) for z, y in SIDE_WINDOW]
        around([c['sb'], c['rb'], c['rt'], c['st']], window, skin, out * sign)
        rim(window, .035, coal, .03, out * sign, .008)
        if sign > 0:
            pts, _ = flat(window, out)
            add([p - out * .012 for p in pts], [(0, 1, 2, 3)], glass)
    y = c['ft'].y
    top = [m(c['rt']), c['rt'], c['st'], c['ft'], m(c['ft']), m(c['st'])]
    add(flat(top, (0, sign, 0))[0], [tuple(range(6))], skin)
    add(flat([m(c['rb']), c['rb'], c['rt'], m(c['rt'])], (0, 0, -sign))[0], [(0, 1, 2, 3)], skin)


ARCH = [(2.5 + .67 * math.cos(math.radians(a)), .56 + .66 * min(1, 1.12 * math.sin(math.radians(a)))) for a in (0, 25, 50, 72, 108, 130, 155, 180)]


def cab_lower():
    """Under the belt: doors, arches, nose, bumper."""
    foot = .62
    with side():
        flankp = lambda z, y: V((SIDE, y, z))
        # The skin round the arch, in strips so that each is flat and convex.
        z0, z1 = 3.56, BACK
        quad(flankp(z0, 1.22), flankp(z0, BELT), flankp(z1, BELT), flankp(z1, 1.22), cream, X)
        quad(flankp(z0, foot), flankp(z0, 1.22), flankp(ARCH[0][0], 1.22), flankp(ARCH[0][0], foot), graphite, X)
        quad(flankp(ARCH[-1][0], foot), flankp(ARCH[-1][0], 1.22), flankp(z1, 1.22), flankp(z1, foot), graphite, X)
        for a, b in zip(ARCH, ARCH[1:]):
            quad(flankp(*a), flankp(a[0], 1.22), flankp(b[0], 1.22), flankp(*b), graphite, X)
            quad((SIDE, a[1], a[0]), (SIDE, b[1], b[0]), (.7, b[1], b[0]), (.7, a[1], a[0]), pitch, (0, .56 - a[1], 2.5 - a[0]))
        quad((.7, foot, ARCH[0][0]), (.7, 1.22, ARCH[0][0]), (.7, 1.22, ARCH[-1][0]), (.7, foot, ARCH[-1][0]), pitch, X)
        # The lip of the arch, standing off the skin.
        hub = V((0, .56, 2.5))
        inner = [flankp(*p) for p in ARCH]
        outer = [p + (V((0, p.y, p.z)) - hub).normalized() * .11 for p in inner]
        for a, b, c, e in zip(inner, inner[1:], outer, outer[1:]):
            away_ = (V((0, (a.y + b.y) / 2, (a.z + b.z) / 2)) - hub).normalized()
            quad(a + X * .06, b + X * .06, e + X * .045, c + X * .045, coal, X)
            quad(c + X * .045, e + X * .045, e, c, coal, away_)
            quad(a, b, b + X * .06, a + X * .06, coal, -away_)
        for a, c in ((inner[0], outer[0]), (inner[-1], outer[-1])):
            quad(a, a + X * .06, c + X * .045, c, coal, (0, -1, 0))
        # The door: a plate over the skin, its handle, hinges, an orange band.
        plate(onto(rect(3.36, 1.95, 1.3, 1.94, .05), flankp), cream, .035, X, .012, .004)
        plate(onto(rect(3.28, 2.03, 1.36, 1.53, .02), flankp), red, .018, X, .006, .035)
        for k in range(3):
            plate(onto([(2.42 - .14 * k, 1.6), (2.34 - .14 * k, 1.6), (2.24 - .14 * k, 1.84), (2.32 - .14 * k, 1.84)], flankp), graphite, .006, X, .002, .038)
        grip((SIDE + .04, 1.74, 2.06), (SIDE + .04, 1.74, 2.3), X, .055, .016, coal)
        for y in (1.42, 1.82):
            cube((SIDE + .03, y, 3.41), (.05, .1, .09), graphite, .01)
        # Handrail beside the door, and the steps up to it.
        grip((SIDE, 1.35, 1.86), (SIDE, 2.55, 1.86), (1, 0, 0), .08, .02, handle)
        cube((1.2, .62, 1.72), (.36, .05, .42), tread, .012)
        cube((1.24, .92, 1.75), (.28, .05, .34), tread, .012)
        for z in (1.55, 1.89):
            cube((1.2, .78, z), (.3, .36, .03), graphite, .008)
        # Corner of the nose, and the cheek under it.
        quad((1.1, 1.2, FRONT), (SIDE, 1.2, 3.56), (SIDE, BELT, 3.56), (1.1, BELT, FRONT), cream, (1, 0, 1))
        n = V((1, 0, .76)).normalized()
        face = lambda u, y: V((1.1 + (SIDE - 1.1) * u, y, FRONT + (3.56 - FRONT) * u))
        plate(onto([(.08, 1.28), (.92, 1.28), (.92, 1.92), (.08, 1.92)], face), red, .03, n, .01)
        lamp(onto([(.24, 1.66), (.76, 1.66), (.76, 1.84), (.24, 1.84)], face), amber, n, coal, .03, .035, .03)
        # Mirror arm.
        rail([V((SIDE - .03, 2.62, 3.44)), V((1.5, 2.66, 3.5)), V((1.5, 2.2, 3.5)), V((SIDE - .02, 2.14, 3.5))], .014, coal)
        cube((1.49, 2.43, 3.49), (.06, .36, .2), graphite, .02)
        quad((1.462, 2.28, 3.388), (1.462, 2.58, 3.388), (1.522, 2.58, 3.388), (1.522, 2.28, 3.388), steel, (0, 0, -1))
    # Nose: the flat front with its grille between two lamps.
    quad((-1.1, 1.2, FRONT), (1.1, 1.2, FRONT), (1.1, BELT, FRONT), (-1.1, BELT, FRONT), cream, (0, 0, 1))
    front = lambda x, y: V((x, y, FRONT))
    rim(onto([(-.62, 1.3), (.62, 1.3), (.7, 1.4), (.7, 1.78), (.62, 1.88), (-.62, 1.88), (-.7, 1.78), (-.7, 1.4)], front), .07, graphite, .06, (0, 0, 1), .014, 0, pitch)
    for k in range(6):
        cube((0, 1.41 + .07 * k, FRONT + .025), (1.22, .03, .05), coal, .008, turn('X', 28))
    cube((0, 1.59, FRONT + .05), (.34, .2, .03), red, .01)
    ink((0, 1.59, FRONT + .066), (0, 1, 0), .1, (0, 0, 1), [slash(-.62 + .42 * k, .2, .8, .28, -.4) for k in range(3)], white, .002)
    with side():
        plate(onto([(.78, 1.42), (1.06, 1.42), (1.06, 1.78), (.78, 1.78)], front), coal, .05, (0, 0, 1), .012)
        lamp(onto(oct2(.92, 1.67, .22, .14, .03), lambda x, y: V((x, y, FRONT + .05))), warm, (0, 0, 1), steel, .018, .03)
        lamp(onto(oct2(.92, 1.51, .22, .11, .03), lambda x, y: V((x, y, FRONT + .05))), warm, (0, 0, 1), steel, .018, .03)
    # Bumper: a heavy beam with a winch in its middle, bent back at the ends.
    front_beam = [V((-1.38, 0, 3.52)), V((-1.06, 0, 3.94)), V((1.06, 0, 3.94)), V((1.38, 0, 3.52))]
    back_beam = [V((-1.3, 0, 3.4)), V((-1.0, 0, 3.7)), V((1.0, 0, 3.7)), V((1.3, 0, 3.4))]
    slab([p + V((0, .58, 0)) for p in front_beam + back_beam[::-1]], UP_, 0, .6, graphite, .035)
    cube((0, .78, 3.95), (.86, .26, .1), coal, .025)
    tube([(-.3, .78, 3.98), (.3, .78, 3.98)], .075, steel, 10)
    for x in (-.35, .35):
        cube((x, .78, 3.98), (.05, .2, .08), graphite, .012)
    cube((0, 1.0, 3.95), (1.5, .07, .05), red, .012)
    with side():
        rail([V((.72, .7, 3.94)), V((.72, .7, 3.985)), V((.72, .86, 3.985)), V((.72, .86, 3.94))], .026, handle)
        lamp([V((.88, .72, 3.945)), V((1.02, .72, 3.945)), V((1.02, .86, 3.945)), V((.88, .86, 3.945))], amber, (0, 0, 1), coal, .02, .03)
        bolts([(1.0, 1.08, 3.94), (.5, 1.08, 3.94)], (0, 0, 1), .025, steel)
    quad((-1.3, 1.19, 3.6), (1.3, 1.19, 3.6), (1.08, 1.19, FRONT), (-1.08, 1.19, FRONT), graphite, (0, 1, 0))
    # Behind and beneath.
    quad((-SIDE, .95, BACK), (SIDE, .95, BACK), (SIDE, BELT, BACK), (-SIDE, BELT, BACK), graphite, (0, 0, -1))
    quad((-.7, .95, BACK), (.7, .95, BACK), (.7, .95, 3.6), (-.7, .95, 3.6), pitch, (0, -1, 0))


UP_ = V((0, 1, 0))


def roof():
    """A shield over the cab, a bar of lamps, two beacons, a hatch, the air intake."""
    pts = [V((-1.12, EAVE, BACK + .08)), V((1.12, EAVE, BACK + .08)), V((1.12, EAVE, 3.16)), V((.92, EAVE, 3.44)), V((-.92, EAVE, 3.44)), V((-1.12, EAVE, 3.16))]
    plate(pts, cream, .05, UP_, .02)
    plate([V((-.5, EAVE + .05, 2.0)), V((.5, EAVE + .05, 2.0)), V((.5, EAVE + .05, 2.75)), V((-.5, EAVE + .05, 2.75))], graphite, .035, UP_, .012)
    # The brow, with four lamps under the shield's edge.
    brow = [V((-.96, 0, 3.52)), V((.96, 0, 3.52)), V((.9, 0, 3.3)), V((-.9, 0, 3.3))]
    slab([p + UP_ * (EAVE + .01) for p in brow], UP_, 0, .13, graphite, .02)
    for x in (-.66, -.24, .24, .66):
        lamp([V((x - .15, EAVE + .035, 3.522)), V((x + .15, EAVE + .035, 3.522)), V((x + .15, EAVE + .115, 3.522)), V((x - .15, EAVE + .115, 3.522))], warm, (0, 0, 1), coal, .014, .02)
    with side():
        tube([(.98, EAVE + .04, 2.05), (.98, EAVE + .09, 2.05)], .075, coal, 10)
        rings([[V((.98 + r * math.cos(k * math.tau / 10), y, 2.05 + r * math.sin(k * math.tau / 10))) for k in range(10)]
               for r, y in ((.055, EAVE + .09), (.055, EAVE + .16), (.035, EAVE + .19))][::-1], amber)
        stroke([V((1.0, EAVE + .05, 2.3)), V((1.0, EAVE + .05, 3.12))], .1, red, .02, UP_, .006)
    # A whip aerial, short: a gate has a height.
    rail([V((-.8, EAVE + .05, 2.2)), V((-.8, EAVE + .19, 2.16))], .01, coal)


def between():
    """What stands between the cab and the freight: the pack, its cooler, the hoses."""
    cube((0, 1.9, 1.56), (1.5, 1.4, .24), graphite, .03)
    for k in range(9):
        cube((0, 1.42 + .12 * k, 1.44), (1.3, .05, .02), coal)
    with side():
        tube([(1.02, 1.2, 1.56), (1.02, 2.95, 1.56)], .11, steel, 12)
        tube([(1.02, 1.7, 1.56), (1.02, 2.5, 1.56)], .135, coal, 12)
        for y in (1.6, 2.6):
            cube((.88, y, 1.56), (.3, .05, .09), graphite, .01)
        rail([V((.42, 2.2, 1.44)), V((.46, 2.0, 1.36)), V((.4, 1.5, 1.38)), V((.36, 1.28, 1.44))], .025, web)


def chassis():
    with side():
        cube((.42, .86, -.95), (.12, .24, 5.9), graphite, .015)
        # Battery pack and tool locker between the axles, on both sides.
        cube((1.02, .82, .42), (.66, .5, 1.42), coal, .035)
        plate([V((1.35, .62, 1.05)), V((1.35, 1.02, 1.05)), V((1.35, 1.02, .46)), V((1.35, .62, .46))], graphite, .025, X, .01)
        plate([V((1.35, .62, .38)), V((1.35, 1.02, .38)), V((1.35, 1.02, -.21)), V((1.35, .62, -.21))], graphite, .025, X, .01)
        for z in (.75, .08):
            cube((1.385, .94, z), (.03, .05, .16), steel, .006)
        for k in range(3):
            plate([V((1.375, .68, .98 - .1 * k)), V((1.375, .68, .92 - .1 * k)), V((1.375, .84, .86 - .1 * k)), V((1.375, .84, .92 - .1 * k))], handle, .004, X, .001)
        # Bed edge: a rail with stake pockets, its marker lamps.
        cube((1.32, 1.2, -1.3), (.1, .15, 5.32), graphite, .02)
        for k in range(9):
            cube((1.375, 1.2, 1.2 - .62 * k), (.03, .11, .09), coal, .006)
        for z in (.9, -.95, -3.75):
            lamp([V((1.39, 1.17, z + .08)), V((1.39, 1.17, z - .08)), V((1.39, 1.23, z - .08)), V((1.39, 1.23, z + .08))], amber, X, coal, .012, .015)
        # Mudguards over the rear pair, hung from the bed; flaps behind.
        for z in AXLES[1:]:
            ring = [V((0, .54 + .6 * math.sin(math.radians(a)), z + .62 * math.cos(math.radians(a)))) for a in (28, 52, 76, 104, 128, 152)]
            for a, b in zip(ring, ring[1:]):
                if min(a.y, b.y) > 1.11:
                    continue
                away_ = ((a + b) / 2 - V((0, .54, z))).normalized()
                q = [a + X * 1.38, b + X * 1.38, b + X * .95, a + X * .95]
                quad(*[p + away_ * .025 for p in q], coal, away_)
                quad(*q, pitch, -away_)
                quad(q[0], q[1], q[1] + away_ * .025, q[0] + away_ * .025, coal, X)
        cube((1.17, .62, -3.7), (.42, .5, .02), web)
        cube((1.17, .92, -3.71), (.44, .07, .04), steel, .006)
        # Springs and arms.
        for z in AXLES:
            cube((.62, .72, z), (.09, .06, 1.0), steel, .01)
            cube((.62, .66, z), (.16, .1, .2), coal, .015)
            tube([(.72, .62, z + .12), (.55, 1.02, z + .2)], .045, handle, 8)
    for z in (-3.7, -2.35, -.4, 1.1):
        cube((0, .86, z), (.8, .18, .1), graphite, .012)
    for z in AXLES:
        tube([(-.98, RADIUS, z), (.98, RADIUS, z)], .075, graphite, 8)
        slab([V((.2 * math.cos(k * math.tau / 8), RADIUS + .2 * math.sin(k * math.tau / 8), z - .13)) for k in range(8)], V((0, 0, 1)), 0, .26, coal, .03)
    tube([(0, .62, 2.3), (0, .62, -2.9)], .05, steel, 8)
    # The bed.
    cube((0, 1.2, -1.3), (2.6, .1, 5.3), coal, .01)
    # Tail: a beam with the lamps, a hitch, a step.
    cube((0, .95, -3.93), (2.5, .22, .1), graphite, .02)
    cube((0, .72, -3.9), (1.5, .06, .16), tread, .01)
    cube((0, .84, -3.9), (.24, .2, .16), steel, .02)
    with side():
        lamp([V((.78, .9, -3.982)), V((1.14, .9, -3.982)), V((1.14, 1.01, -3.982)), V((.78, 1.01, -3.982))], ember, (0, 0, -1), coal, .02, .018)
        lamp([V((.6, .9, -3.982)), V((.72, .9, -3.982)), V((.72, 1.01, -3.982)), V((.6, 1.01, -3.982))], amber, (0, 0, -1), coal, .016, .018)
        cube((.55, .8, -3.9), (.05, .2, .1), graphite, .008)


def case(z1, length, top, main, band, doors):
    """A freight case, front end at z1: posts, corner castings, folded walls."""
    x, y0, z0 = 1.33, BED, z1 - length
    inn = .045
    with side():
        for z in (z1 - .06, z0 + .06):
            cube((x - .06, (y0 + top) / 2, z), (.12, top - y0, .12), graphite, .015)
            for y in (y0 + .06, top - .05):
                cube((x - .045, y, z), (.13, .13, .14), steel, .015)
        for y in (y0 + .05, top - .045):
            cube((x - .05, y, (z0 + z1) / 2), (.1, .1, length - .2), graphite, .012)
        # The folded wall.
        a, b = z1 - .12, z0 + .12
        lo, hi = y0 + .1, top - .09
        n = round((a - b) / .27)
        w = (a - b) / n
        split = lo + (hi - lo) * .3
        for k in range(n):
            q = [a - w * k, a - w * (k + .2), a - w * (k + .5), a - w * (k + .7), a - w * (k + 1)]
            h = [x - inn, x - inn, x - .012, x - .012, x - inn]
            for (za, xa), (zb, xb) in zip(zip(q, h), zip(q[1:], h[1:])):
                out = V((za - zb, 0, xb - xa))
                quad((xa, lo, za), (xa, split, za), (xb, split, zb), (xb, lo, zb), band, out)
                quad((xa, split, za), (xa, hi, za), (xb, hi, zb), (xb, split, zb), main, out)
        plate([V((x - .012, split + .12, a - .3)), V((x - .012, split + .55, a - .3)), V((x - .012, split + .55, a - 1.05)), V((x - .012, split + .12, a - 1.05))], graphite, .016, X, .005)
        lamp([V((x, y0 + .032, z1 - .5)), V((x, y0 + .032, z1 - .8)), V((x, y0 + .068, z1 - .8)), V((x, y0 + .068, z1 - .5))], amber, X, None, 0, .006)
    for s in (1, -1):
        ink((s * (x + .004), split + .335, a - .675), UP_, .3, (s, 0, 0), [slash(-1.0 + .42 * k, .22, .8, .28, -.4) for k in range(2)] + [[(.1, -.4), (.95, -.4), (.95, -.1), (.1, -.1)], [(.1, .05), (.95, .05), (.95, .35), (.1, .35)]], white)
    # Roof: a sheet with three ribs, between two rails.
    quad((-x + .1, top - .03, z1 - .1), (x - .1, top - .03, z1 - .1), (x - .1, top - .03, z0 + .1), (-x + .1, top - .03, z0 + .1), main, UP_)
    for k in range(5):
        cube((0, top - .02, z1 - .35 - (length - .7) * k / 4), (2.3, .035, .1), main, .008)
    for z, s in ((z1, 1), (z0, -1)):
        for y in (y0 + .05, top - .045):
            cube((0, y, z - s * .05), (2.4, .1, .1), graphite, .012)
        if s < 0 and doors:
            continue
        quad((-x + .1, lo, z - s * .05), (x - .1, lo, z - s * .05), (x - .1, hi, z - s * .05), (-x + .1, hi, z - s * .05), main, (0, 0, s))
        for k in range(5):
            cube(((k - 2) * .46, (lo + hi) / 2, z - s * .035), (.12, hi - lo, .05), main, .01)
    if doors:
        quad((-x + .1, lo, z0 + .055), (x - .1, lo, z0 + .055), (x - .1, hi, z0 + .055), (-x + .1, hi, z0 + .055), pitch, (0, 0, -1))   # seen between the two
        with side():
            f = lambda px, y: V((px, y, z0 + .05))
            plate(onto([(.015, lo + .01), (1.2, lo + .01), (1.2, hi - .01), (.015, hi - .01)], f), band, .035, (0, 0, -1), .012)
            for y0_, y1_ in ((lo + .1, lo + .62), (lo + .74, hi - .12)):
                rim(onto([(.12, y0_), (1.08, y0_), (1.08, y1_), (.12, y1_)], lambda px, y: V((px, y, z0 + .015))), .05, main, .014, (0, 0, -1), .005)
            for px in (.24, .92):
                tube([(px, lo - .02, z0 - .005), (px, hi + .02, z0 - .005)], .018, steel, 6)
                for y in (lo + .06, (lo + hi) / 2, hi - .06):
                    cube((px, y, z0 - .002), (.09, .05, .04), graphite, .006)
                cube((px - .09, lo + .68, z0 - .025), (.26, .035, .03), handle, .006)
            for y in (lo + .15, (lo + hi) / 2, hi - .15):
                cube((1.2, y, z0 + .01), (.1, .12, .05), graphite, .01)


def stakes():
    """The open bed: a floor of planks, a low sill, posts and two rails a side, a gate behind."""
    z1, z0, top = -1.32, -3.92, 2.16
    for k in range(6):
        cube(((k - 2.5) * .43, BED - .005, (z1 + z0) / 2), (.415, .03, z1 - z0 - .06), tread, .006)
    with side():
        cube((1.305, BED + .06, (z1 + z0) / 2), (.09, .16, z1 - z0), graphite, .015)
        for z in (z1 - .06, -2.2, -3.04, z0 + .06):
            cube((1.31, (BED + top) / 2, z), (.07, top - BED, .09), graphite, .012)
            cube((1.31, top + .01, z), (.085, .05, .11), steel, .01)
        for y, c in ((1.62, red), (2.02, red)):
            cube((1.31, y, (z1 + z0) / 2), (.045, .13, z1 - z0 - .1), c, .012)
        for z in (-1.76, -2.62, -3.48):       # rings to lash to
            cube((1.36, BED + .03, z), (.03, .07, .1), steel, .006)
        cube((1.21, 1.62, z0 + .03), (.09, .72, .09), graphite, .012)
        cube((1.12, 1.44, z0 - .005), (.06, .09, .05), handle, .006)
    cube((0, BED + .13, z0 + .03), (2.34, .3, .06), red, .015)
    cube((0, BED + .13, z0 - .004), (1.5, .14, .012), graphite, .004)
    for y in (1.72, 1.94):
        cube((0, y, z0 + .03), (2.34, .06, .05), graphite, .01)


def straps(z, top):
    """A lashing over a case, down to the rail."""
    w = .05
    path = [V((-1.375, 1.25, z)), V((-1.352, top - .02, z)), V((-1.3, top + .025, z)), V((1.3, top + .025, z)), V((1.352, top - .02, z)), V((1.375, 1.25, z))]
    for a, b in zip(path, path[1:]):
        d = (b - a).normalized()
        out = V((-d.y, d.x, 0))
        out = out if out.dot((a + b) / 2 - V((0, 2, z))) > 0 else -out
        quad(a - V((0, 0, w)), a + V((0, 0, w)), b + V((0, 0, w)), b - V((0, 0, w)), strap, out)
        quad(a - V((0, 0, w)) - out * .02, a + V((0, 0, w)) - out * .02, b + V((0, 0, w)) - out * .02, b - V((0, 0, w)) - out * .02, strap, -out)
    with side():
        cube((1.395, 1.5, z), (.035, .2, .12), steel, .006)
        cube((1.415, 1.56, z), (.02, .06, .16), handle)


def wheel():
    """Round the origin, axle along X, outside at +X: a tyre with lugs, a dished rim, a hub."""
    n = 28
    R, W = RADIUS, TYRE / 2
    ring = lambda x, r, m=n, a=0.: [V((x, r * math.cos((k + a) * math.tau / m), r * math.sin((k + a) * math.tau / m))) for k in range(m)]
    prof = [(-W * .72, R * .56), (-W, R * .72), (-W * .97, R * .87), (-W * .74, R * .955), (W * .74, R * .955), (W * .97, R * .87), (W, R * .72), (W * .72, R * .56)]
    roll([ring(x, r) for x, r in prof], web, smooth=True)
    # Lugs: two rows, half a step apart, wrapped over the shoulder.
    m = 14
    for s, off in ((1, 0.), (-1, .5)):
        for k in range(m):
            a = (k + off) * math.tau / m
            half = math.tau / m * .29
            def at(x, r, da):
                return V((x, r * math.cos(a + da), r * math.sin(a + da)))
            skew = half * .5
            top = [at(s * .012, R, -half + skew), at(s * .012, R, half + skew), at(s * W * .8, R * .995, half - skew), at(s * W * .8, R * .995, -half - skew)]
            edge = [at(s * W * 1.0, R * .86, half - skew), at(s * W * 1.0, R * .86, -half - skew)]
            base = [at(s * .012, R * .94, -half + skew), at(s * .012, R * .94, half + skew), at(s * W * .8, R * .94, half - skew), at(s * W * .8, R * .94, -half - skew)]
            mid = V((0, math.cos(a), math.sin(a)))
            quad(*top, web, mid)
            quad(top[2], edge[0], edge[1], top[3], web, mid * .5 + X * s)
            quad(base[0], base[1], top[1], top[0], web, X * -s)
            tang = V((0, -math.sin(a), math.cos(a)))
            quad(base[1], base[2], top[2], top[1], web, tang)
            quad(base[3], base[0], top[0], top[3], web, -tang)
            tri(base[2], edge[0], top[2], web, tang)
            tri(base[3], edge[1], top[3], web, -tang)
    # The rim, dished in from outside; a ring of bolts; the hub that stands out of it.
    m = 28
    roll([ring(x, r, m) for x, r in ((W * .74, R * .575), (W * .86, R * .55), (W * .8, R * .5))], red, bands={0: steel}, smooth=False)
    roll([ring(x, r, m) for x, r in ((W * .8, R * .5), (W * .2, R * .44))], graphite)
    roll([ring(x, r, m) for x, r in ((W * .2, R * .44), (W * .16, R * .27))], graphite, smooth=False)
    roll([ring(x, r, 14) for x, r in ((W * .14, R * .29), (W * .5, R * .25), (W * .72, R * .19))], cream, (None, coal), smooth=False)
    for k in range(5):
        a = k * math.tau / 5
        c = V((W * .22, R * .36 * math.cos(a), R * .36 * math.sin(a)))
        cube(c, (.05, .17, .075), coal, .01, turn('X', math.degrees(a)))
        a += math.tau / 10
        bolts([(W * .19, R * .35 * math.cos(a), R * .35 * math.sin(a))], X, .022, steel, .03)
    roll([ring(x, r, 16) for x, r in ((-W * .74, R * .575), (-W * .3, R * .5), (-W * .3, R * .16))], pitch, (None, pitch), smooth=False)


def seat():
    """Drawn facing +Z with the hips of who sits there .47 over the origin."""
    pad((0, .36, .1), (.52, .13, .54), tan, turn('X', -6), .045)
    with side():
        pad((.25, .4, .1), (.1, .15, .52), tanner, turn('X', -6), .035)
        pad((.22, .82, -.24), (.1, .62, .13), tanner, turn('X', -8), .035)
        cube((.18, .15, .06), (.05, .3, .42), graphite, .01)
        tube([(.3, .56, -.14), (.31, .57, .2)], .028, coal, 8)
    pad((0, .82, -.25), (.38, .66, .11), tan, turn('X', -8), .045)
    pad((0, 1.25, -.31), (.27, .2, .09), tan, turn('X', -8), .035)
    cube((0, .02, .06), (.44, .04, .5), coal, .01)
    stroke([V((.17, 1.14, -.2)), V((.06, .82, -.165)), V((-.12, .5, -.1))], .05, strap, .012, (0, .1, 1), .003)


def inside():
    """The cab as one sees it from the seats."""
    d = .06
    greenhouse(-1, wall, rib, d)
    c = cab(d=d)
    f = 3.72
    x = SIDE - d
    quad((-x, FLOOR, BACK + d), (x, FLOOR, BACK + d), (x, FLOOR, f), (-x, FLOOR, f), grit, UP_)
    quad((-x, FLOOR, BACK + d), (x, FLOOR, BACK + d), (x, BELT, BACK + d), (-x, BELT, BACK + d), wall, (0, 0, 1))
    quad((-1.1, FLOOR, f), (1.1, FLOOR, f), (1.1, BELT, FRONT - d), (-1.1, BELT, FRONT - d), wall, (0, 0, -1))
    # A shelf and a locker on the back wall, between and behind the seats.
    cube((0, 1.55, 1.98), (.42, .8, .28), graphite, .02)
    cube((0, 1.7, 2.125), (.34, .34, .015), rib)
    cube((0, 1.74, 2.14), (.12, .03, .02), handle)
    # The dash: a deep shelf under the glass, its face, vents and one row of buttons.
    shelf = [V((-x, 0, 3.5)), V((x, 0, 3.5)), V((1.06, 0, FRONT - d - .01)), V((-1.06, 0, FRONT - d - .01))]
    slab([p + UP_ * 1.9 for p in shelf], UP_, 0, .09, coal, .015)
    slab([p + UP_ * 1.62 for p in [V((-x, 0, 3.56)), V((x, 0, 3.56)), V((1.12, 0, FRONT - d - .02)), V((-1.12, 0, FRONT - d - .02))]], UP_, 0, .28, rib, .02)
    cube((0, 1.93, 3.49), (2.5, .05, .04), red, .01)
    for px in (-1.12, -.2, .2, 1.12):
        cube((px, 1.79, 3.552), (.2, .1, .02), coal)
        for k in range(3):
            cube((px, 1.76 + .03 * k, 3.54), (.17, .008, .02), steel)
    cube((0, 1.42, 3.42), (.36, .56, .34), graphite, .03, turn('X', 14))
    lamp([V((-.14, 1.5, 3.262)), V((.14, 1.5, 3.262)), V((.14, 1.66, 3.302)), V((-.14, 1.66, 3.302))], lamps['buttons'], (0, .25, -1), coal, .012, .012)
    lamp([V((-1.0, 1.7, 3.55)), V((-.42, 1.7, 3.55)), V((-.42, 1.73, 3.55)), V((-1.0, 1.73, 3.55))], cyan, (0, 0, -1), None, 0, .004)
    with side():
        flankp = lambda z, y: V((x, y, z))
        quad(flankp(3.56, FLOOR), flankp(3.56, BELT), flankp(BACK + d, BELT), flankp(BACK + d, FLOOR), wall, -X)
        quad((x, FLOOR, 3.56), (1.1, FLOOR, f), (1.1, BELT, FRONT - d), (x, BELT, 3.56), wall, (-1, 0, -1))
        # The door's lining: a card, an arm rest, a pull, a map pocket.
        plate(onto(rect(3.34, 2.0, 1.24, 1.93, .06), flankp), rib, .025, -X, .01)
        plate(onto(rect(3.24, 2.1, 1.52, 1.78, .04), flankp), tan, .02, -X, .008, .025)
        cube((x - .06, 1.66, 2.55), (.09, .06, .62), coal, .02)
        cube((x - .045, 1.36, 2.65), (.06, .2, .8), coal, .012)
        grip((x - .02, 2.12, 1.95), (x - .02, 2.7, 1.95), -X, .06, .014, handle)
        cube((.55, 2.88, 3.36), (.42, .015, .16), rib, 0, turn('X', 24))     # sun blind
        cube((1.0, FLOOR + .03, 2.6), (.05, .05, 1.4), steel, .008)
        for px in (.4, .68):
            cube((px, FLOOR + .14, 3.58), (.1, .16, .03), steel, .006, turn('X', 35))
        with placed((EYE.x, FLOOR, EYE.z - .08)):
            seat()
    # Overhead: a console with a lamp, two straps.
    y = c['ft'].y
    cube((0, y - .05, 2.9), (.5, .1, .7), graphite, .025)
    lamp([V((-.2, y - .1, 2.6)), V((.2, y - .1, 2.6)), V((.2, y - .1, 2.8)), V((-.2, y - .1, 2.8))], warm, (0, -1, 0), coal, .015, .01)
    lamp([V((-.18, y - .1, 2.85)), V((.18, y - .1, 2.85)), V((.18, y - .1, 3.13)), V((-.18, y - .1, 3.13))], lamps['buttons'], (0, -1, 0), coal, .012, .008)


with node('body'):
    greenhouse(1, cream, coal)
    cab_lower()
    roof()
    between()
    chassis()
    case(1.28, 2.58, 3.08, cream, red, False)
    stakes()
    straps(.0, 3.08)
with node('cabin', cabin=True):
    inside()
for i, axle in enumerate('fmr'):
    for s, lr in ((1, 'l'), (-1, 'r')):
        at = V((s * TRACK, RADIUS, AXLES[i]))
        with node('wheel.' + axle + lr, at):
            with placed(at, 0, s < 0):
                wheel()


def page_uv(layer):
    pass


def density(name, b, at, ny, area):
    """The texels go to what is seen from near."""
    if b:
        k = 1.4 if at.y > 1.6 else .8
        return k * (.6 if at.z < 2.2 else 1)
    if name.startswith('wheel'):
        return .8 if name[6] == 'f' else .55
    k = 1. if at.z > 1.7 else .8
    if ny < -.7 or at.y < .75 and abs(at.x) < 1:
        k *= .35
    if ny > .7 and at.y > 2.7:
        k *= .5
    return k * .8 if area < .004 else k


def deliver(objects):
    root = bpy.data.objects.new('vehicle.truck.neutral', None)
    bpy.context.collection.objects.link(root)
    for o in objects.values():
        if o.parent is None:
            o.parent = root
    for name, at in (('cockpit', EYE), ('seat.driver', EYE), ('seat.passenger.0', V((-EYE.x, EYE.y, EYE.z))), ('load', V((0, BED + .012, LOAD)))):
        e = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(e)
        e.parent, e.location = root, TURN @ at
    path = art / ('build/truck/draft.glb' if DRAFT else 'vehicles/truck.neutral.v1.glb')
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', export_yup=True, export_animations=False, export_extras=False)
    tris = sum(len(o.data.polygons) for o in objects.values())
    if not DRAFT:
        write_row(dict(
            id='vehicle.truck.neutral.v1', file='vehicles/truck.neutral.v1.glb', tris=tris, license='CC0', source='tools/bpy/truck.py',
            description='Freight Truck, 2 seats, six wheels, a container and an open bed for the cases of its hold, unbranded. -Z forward, origin at ground, 8.0 m long, 3.2 m tall. '
                        'Modelled inside and out; paint and wear are baked. Mounts: cockpit, seat.driver, seat.passenger.0, load (the open bed\'s front edge). '
                        'Wheels: wheel.fl, wheel.fr, wheel.ml, wheel.mr, wheel.rl, wheel.rr.',
            source_url='tools/bpy/truck.py', author='Space Adventure', pbr=True), 'vehicle.')
    print('TRUCK', tris, 'triangles', path.stat().st_size // 1024, 'KB')
    for n in ('body',):
        o = objects[n]
        xs = [o.matrix_world @ v.co for v in o.data.vertices]
        print('TRUCK box', [round(f(p[a] for p in xs), 3) for a in range(3) for f in (min, max)])


finish_craft('truck', 'Truck', deliver, page_uv, density, ('cabin',), aside=('wheel',))
