"""The lift that brings a ship or a rover up out of a port's floor (#518). Blender 4.5, metres, Z up.
blender -b --python lift.py -- [Lift.blend]

One model, laid out like field.py: X is the port's west, Y its north, where the ship's nose
points; zero is the floor. client/godot/Game/HangarLift.cs moves the nodes:
  frame            the lip round the opening and the shaft under it, stands still
  leaf.l, leaf.r   the hatch: sinks by SINK, then slides aside by SLIDE under the floor
  plate            the platform, drawn at the top of its way, with the scout's berth marks
  rail             guard rails, drawn up
  rail.warn, lamp.warn, lamp.ready   lamps that are shown or not
The shaft has faces towards the inside only.
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
import station_kit as kit
from station_kit import box, plate, strip, finish, tube, ivory, steel, rim, ink, navy, brass, warm, mint, safety

HX, HY = 4.2, 4.7            # half the opening
EDGE = .3                    # width of the frame: 10 m from end to end, a berth
DEEP = 5.5                   # the shaft's floor
TRAVEL = 5.                  # the platform's way
SINK, SLIDE = .22, 4.45
OUT = .24                    # how far the shaft's walls stand back from the opening
TOP = .04                    # hatch and platform, a hand's width over the port's paving

deck = finish('Landing plate', '697887', .76, .12)
paint = finish('Stencil paint', 'e9dec4', .62)
amber = finish('Stencil ochre', 'e89a27', .6)
kit.flat |= {paint, amber}
warn = finish('Hazard lamp', 'ff8a12', .3, light=2.4)
ready = finish('Ready lamp', '6dffb0', .3, light=1.6)
strip_light = finish('Shaft light', 'ffe2b0', .3, light=5)
nodes = []


def node(name, z=0.):
    """What was drawn since the last one becomes this node."""
    nodes.append(kit.solidify(name))


def word(text, x, y, size, z, color, turn=0):
    """Paint for whoever looks north: the model is drawn turned by half a circle."""
    kit.stencil(text, x, y, size, z, color, turn)


def wall(points, color):
    """One face that looks at the middle of the shaft."""
    face = kit.bm.faces.new([kit.bm.verts.new(p) for p in points])
    face.normal_update()
    if face.normal.dot(Vector((0, 0, -DEEP/2))-face.calc_center_median()) < 0:
        face.normal_flip()
    face.material_index = list(kit.materials).index(color)


def on_wall(side, u, z, w, h, color, out=0.):
    """A flat panel on a wall; side is 'n', 's', 'e' or 'w', u along it, out towards the middle."""
    a = (HY if side in 'ns' else HX)+OUT-out
    s = 1 if side in 'nw' else -1
    pts = [(u+p*w/2, z+q*h/2) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    wall([(p, a*s, q) if side in 'ns' else (a*s, p, q) for p, q in pts], color)


def rib(side, u, z, w, h, d, color, bevel=0.):
    """A box that stands out of a wall by d."""
    a = (HY if side in 'ns' else HX)+OUT-d/2
    s = 1 if side in 'nw' else -1
    if side in 'ns':
        box(u, a*s, z, w, d, h, color, bevel)
    else:
        box(a*s, u, z, d, w, h, color, bevel)


def wall_word(side, text, u, z, size, color):
    """Lettering on a wall, upright for whoever looks at it from inside."""
    before = set(kit.bm.verts)
    kit.stencil(text, 0, 0, size, 0, color)
    fresh = [v for v in kit.bm.verts if v not in before]
    a = (HY if side in 'ns' else HX)+OUT-.055
    for v in fresh:
        p, q = v.co.x, v.co.y
        v.co = {'n': (u+p, a, z+q), 's': (u-p, -a, z+q), 'w': (a, u-p, z+q), 'e': (-a, u+p, z+q)}[side]
    for face in {f for v in fresh for f in v.link_faces}:
        face.normal_update()
        if face.normal.dot(Vector((0, 0, z))-face.calc_center_median()) < 0:
            face.normal_flip()


def hazard(x, y, w, d, z, step=.36):
    """Black and ochre slants on a bar that lies along its longer side."""
    along = d > w
    length, wide = (d, w) if along else (w, d)
    n = round(length/step)
    s = length/n
    for i in range(n):
        a = -length/2+i*s
        lean = min(wide, s*.5)
        quad = [(a, -wide/2), (a+s*.5, -wide/2), (min(a+s*.5+lean, length/2), wide/2), (min(a+lean, length/2), wide/2)]
        plate([(x+q, y+p) if along else (x+p, y+q) for p, q in quad], z, brass)


# ---- the lip round the opening ----------------------------------------------
for s in (-1, 1):
    box(s*(HX+EDGE/2), 0, -.035, EDGE, 2*(HY+EDGE), .17, ink, .018)
    box(0, s*(HY+EDGE/2), -.035, 2*HX, EDGE, .17, ink, .018)
    hazard(s*(HX+.2), 0, .13, 2*HY, .053)
    hazard(0, s*(HY+.2), 2*HX-.2, .13, .053)
    # The slot the rails come out of.
    plate([(s*(HX+.07+a), b) for a, b in ((-.03, -HY), (.03, -HY), (.03, HY), (-.03, HY))], .0525, steel)
    plate([(b, s*(HY+.07+a)) for a, b in ((-.03, -HX), (.03, -HX), (.03, HX), (-.03, HX))], .0525, steel)
# Under the lip: a slot on both long sides for the leaves, a beam on the others.
for s in (-1, 1):
    side = 'w' if s > 0 else 'e'
    wall([(s*(HX+.6), a, b) for a, b in ((-HY, -.1), (HY, -.1), (HY, -.5), (-HY, -.5))], ink)
    wall([(a*s, b, -.12) for a, b in ((HX, -HY), (HX+.6, -HY), (HX+.6, HY), (HX, HY))], ink)
    wall([(a*s, b, -.46) for a, b in ((HX+.01, -HY), (HX+.6, -HY), (HX+.6, HY), (HX+.01, HY))], steel)
    box(s*(HX+.12), 0, -.56, .22, 2*HY, .2, steel, .02)
    box(0, s*(HY+.12), -.4, 2*HX+.4, .22, .56, steel, .02)
    # Rollers that carry the leaves.
    for j in range(-3, 4):
        box(s*(HX+.09), 1.4*j, -.44, .12, .3, .07, rim, .015)

# ---- the shaft ---------------------------------------------------------------
low, high = -DEEP, -.66
bands = [(low, -3.92, navy), (-3.72, -2.2, ivory), (-2.0, high, ivory)]
for side in 'nsew':
    half = (HX if side in 'ns' else HY)+OUT
    on_wall(side, 0, (low+high)/2, 2*half, high-low, ink)
    n = 4
    w = 2*half/n
    door = side == 's'
    for k in range(n):
        u = -half+(k+.5)*w
        for a, b, c in bands:
            if door and b < -2.1 and k in (1, 2):
                continue
            rib(side, u, (a+b)/2, w-.1, b-a-.05, .05, c, .018)
        for z in (-3.82, -2.1):
            if door and k in (1, 2):
                continue
            rib(side, u, z, w-.34, .1, .035, ink)
            on_wall(side, u, z, w-.46, .055, strip_light, .037)
    for k in range(n+1):
        u = -half+k*w
        if door and k == 2:
            continue
        rib(side, max(-half+.09, min(half-.09, u)), (low+high)/2, .16, high-low, .12, steel, .02)
# The door the vehicles come through down there.
for j in range(11):
    rib('s', 0, low+.17+.29*j, 4.1, .27, .07, rim, .03)
rib('s', 0, low+3.36, 4.6, .24, .17, brass, .02)
for s in (-1, 1):
    rib('s', 2.18*s, low+1.62, .22, 3.24, .17, brass, .02)
    on_wall('s', 1.45*s, low+3.36, .5, .09, mint, .175)
wall_word('s', 'KEEP CLEAR', 0, -1.33, .62, navy)
wall_word('n', 'VEHICLE LIFT', 0, -1.33, .8, navy)
for side, s in (('e', -1), ('w', 1)):
    # Two guide rails on each long side, the platform's shoes run on them.
    for u in (-2.36, 2.36):
        rib(side, u, (low+high)/2, .34, high-low, .1, ink)
        rib(side, u, (low+high)/2, .12, high-low, .2, brass, .012)
        for j in range(9):
            rib(side, u, low+.3+.55*j, .44, .07, .13, steel)
    wall_word(side, '1 M', 3.55*s, -1.33, .4, navy)
    wall_word(side, '3 M', 3.55*s, -2.98, .4, navy)
    # Pipes behind the ribs.
    for d in (0, .13):
        tube([(s*(HX+OUT-.09), -4.2+d, low), (s*(HX+OUT-.09), -4.2+d, high)], .045, safety if d else rim, 6)
# Rungs for the mechanic.
for j in range(15):
    rib('n', 3.4, low+.35+.3*j, .5, .045, .15, brass)
for x in (3.14, 3.66):
    rib('n', x, (low+high)/2-.1, .05, 4.4, .16, brass)
wall([(a*(HX+OUT), b*(HY+OUT), low) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], ink)
for x in (-2.6, 2.6):
    for y in (-3, 3):
        box(x, y, low+.12, .5, .5, .24, brass, .04)
# Nothing that looks away from the shaft: the slab hides it, and a station has no slab.
for face in [f for f in kit.bm.faces]:
    c, n = face.calc_center_median(), face.normal
    face.normal_update()
    if c.z < -.13 and (face.normal.x*c.x > .001 and abs(c.x) > HX+.1 or face.normal.y*c.y > .001 and abs(c.y) > HY+.1 or
                       face.normal.z < -.9 and c.z < low+.02):
        kit.bm.faces.remove(face)
node('frame')

# ---- the hatch ---------------------------------------------------------------
TEETH = 8
for s, name in ((-1, 'leaf.r'), (1, 'leaf.l')):
    for k in range(TEETH):
        w = 2*HY/TEETH
        y = -HY+(k+.5)*w
        tip = .2 if (k % 2 == 0) == (s > 0) else -.2       # how far it reaches over the middle
        a, b = -tip+.006, HX-.015
        box(s*(a+b)/2, y, TOP-.08, b-a, w-(.012 if k else 0), .16, steel, .012)
        for j in range(3):
            c = 1.05+1.05*j
            box(s*c, y, TOP-.004, .96, w-.12, .012, deck)
        plate([(s*(a+.04), y-w/2+.05), (s*(a+.34), y-w/2+.05), (s*(a+.34), y+w/2-.05), (s*(a+.04), y+w/2-.05)], TOP+.003, ink)
        for j in range(3):
            q = y-w/2+.08+j*w/3
            plate([(s*(a+.05), q), (s*(a+.33), q+.1), (s*(a+.33), q+.27), (s*(a+.05), q+.17)], TOP+.005, brass)
        for j in (0, 1):
            box(s*(b-.12), y+(j-.5)*.5, TOP, .07, .07, .012, rim)
    strip((s*3.93, -HY+.12), (s*3.93, HY-.12), .1, TOP+.004, amber)
    word('VEHICLE LIFT', s*2.35, 0, .74, TOP+.006, paint, -90*s)
    node(name)

# ---- the platform ------------------------------------------------------------
gap = .02
box(0, 0, TOP-.19, 2*(HX-gap), 2*(HY-gap), .36, ink, .02)
nx, ny = 6, 7
for i in range(nx):
    for j in range(ny):
        w, d = 2*(HX-.16)/nx, 2*(HY-.16)/ny
        box(-HX+.16+(i+.5)*w, -HY+.16+(j+.5)*d, TOP-.004, w-.02, d-.02, .012, deck if (i*3+j*5) % 11 else steel)
for s in (-1, 1):
    # The edge one sees while it stands lower than the floor.
    for j in range(26):
        y = -HY+.2+.36*j
        kit.shape([(s*(HX-gap+.002), y+a, TOP-.03-b) for a, b in ((0, 0), (.18, 0), (.3, .26), (.12, .26))], [(0, 1, 2, 3)], brass)
    for j in range(23):
        x = -HX+.2+.36*j
        kit.shape([(x+a, s*(HY-gap+.002), TOP-.03-b) for a, b in ((0, 0), (.18, 0), (.3, .26), (.12, .26))], [(0, 1, 2, 3)], brass)
    for e in (-1, 1):
        # Corners of the berth, as on the port's row.
        strip((3.96*s, 4.46*e), (3.96*s, 2.7*e), .14, TOP+.006, brass)
        strip((4.03*s, 4.46*e), (2.75*s, 4.46*e), .14, TOP+.006, brass)
        box(3.3*s, 1.9*e, TOP+.002, .2, .2, .012, ink)
        box(3.3*s, 1.9*e, TOP+.008, .11, .04, .02, rim)
    for j in range(-2, 3):
        box(4.05*s, .9*j, TOP+.002, .09, .3, .014, ink)
        box(4.05*s, .9*j, TOP+.006, .05, .24, .014, warm)
for x, y in ((0, 2.95), (1.62, -1.45), (-1.62, -1.45)):
    for w, d, z, c in ((1, 1.24, .006, paint), (.88, 1.12, .008, ink)):
        plate([(x+a*w/2, y+b*d/2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], TOP+z, c)
    strip((x-.33, y+.41), (x+.33, y+.41), .1, TOP+.01, amber)
strip((0, -4.2), (0, 2.1), .14, TOP+.007, paint, .8, .5)
plate([(-.4, 3.72), (.4, 3.72), (0, 4.4)], TOP+.007, paint)
node('plate')

# ---- the rails ---------------------------------------------------------------
posts = [(s*(HX+.07), -4.68+1.56*j) for s in (-1, 1) for j in range(7)]+[(-2.8+1.4*j, s*(HY+.07)) for s in (-1, 1) for j in range(5)]
for x, y in posts:
    box(x, y, .45, .055, .055, .92, steel, .008)
for s in (-1, 1):
    for z, c, h in ((.9, brass, .07), (.48, steel, .04)):
        box(s*(HX+.07), 0, z, .05, 2*HY+.18, h, c, .012)
        box(0, s*(HY+.07), z, 2*HX+.18, .05, h, c, .012)
for x, y in posts:
    box(x, y, .97, .065, .065, .07, ink)
node('rail')
for x, y in posts:
    box(x, y, .975, .075, .075, .08, warn)
node('rail.warn')
for name, color, shift in (('lamp.warn', warn, 0), ('lamp.ready', ready, 0)):
    for s in (-1, 1):
        for j in range(-3, 4):
            box(s*(HX+.2), 1.4*j, .06, .1, .24, .02, color)
        for j in range(-2, 3):
            box(1.5*j, s*(HY+.2), .06, .24, .1, .02, color)
    node(name)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=str(kit.art/'structs/lift.glb'), export_format='GLB', use_selection=True,
                          export_yup=True, export_animations=False)
tris = sum(len(o.data.polygons) for o in nodes)
kit.rows.append(dict(id='struct.lift.v1', file='structs/lift.glb', tris=tris, license='CC0', source='tools/bpy/lift.py',
                     description='Vehicle lift: hatch, shaft, platform and guard rails', author='Space Adventure', pbr=True))
print('LIFT', tris, {o.name: len(o.data.polygons) for o in nodes})
kit.finish_kit()
