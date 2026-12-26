"""Helpers for the capitals and stations of the three factions (docs/WORLDS.md),
on top of station_kit. Used by tidemark, cinderbank and ilex.
One unit is one metre. +Y is the front in Blender, +Z in the game; X is mirrored,
so whatever a collider follows is the same on both sides.
"""
import math
import station_kit as kit
from station_kit import box, tube, shape, plate, strip, circle, export
from mathutils import Vector

sides = (-1, 1)


def bar(a, b, r, c, n=6):
    tube([a, b], r, c, n)


def pole(x, y, z, h, r, c, n=8):
    bar((x, y, z), (x, y, z+h), r, c, n)


def extrude(points, axis, at, depth, c):
    """An outline (across, up) swept along X or Y, its middle at `at`."""
    n = len(points)
    pts = [(p, v, z) if axis == 'y' else (v, p, z) for v in (at-depth/2, at+depth/2) for p, z in points]
    shape(pts, [tuple(range(n)), tuple(range(n, 2*n))] +
          [(j, (j+1) % n, (j+1) % n+n, j+n) for j in range(n)], c)


def tier(x, y, z0, z1, w0, d0, w1, d1, c, dy=0):
    """A block with battered walls. dy moves its top."""
    pts = [(x+a*w0/2, y+b*d0/2, z0) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    pts += [(x+a*w1/2, y+dy+b*d1/2, z1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    shape(pts, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], c)


def lathe(x, y, profile, c, n=16, smooth=True, turn=0):
    """(radius, z) from the bottom up, turned round a vertical axis."""
    pts, rings = [], []
    for r, z in profile:
        if r < .001:
            rings.append([len(pts)])
            pts.append((x, y, z))
            continue
        rings.append(list(range(len(pts), len(pts)+n)))
        pts += [(x+r*math.cos(math.tau*(i+turn)/n), y+r*math.sin(math.tau*(i+turn)/n), z) for i in range(n)]
    faces = []
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i+1) % n
            if len(a) == 1:
                faces.append((a[0], b[j], b[i]))
            elif len(b) == 1:
                faces.append((a[i], a[j], b[0]))
            else:
                faces.append((a[i], a[j], b[j], b[i]))
    for ring in (rings[0], rings[-1]):
        if len(ring) > 1:
            faces.append(tuple(ring))
    shape(pts, faces, c, smooth=smooth)


def hoop(x, y, z, r, band, depth, c, n=32, start=0, end=360, flat=False):
    """A ring of square section that stands across Y, or lies when flat; whole or an arc."""
    whole = end-start >= 360
    m = n if whole else n+1
    pts = []
    for i in range(m):
        t = math.radians(start+(end-start)*i/n)
        for q, v in ((r-band/2, -depth/2), (r+band/2, -depth/2), (r+band/2, depth/2), (r-band/2, depth/2)):
            pts.append((x+q*math.cos(t), y+q*math.sin(t), z+v) if flat else
                       (x+q*math.cos(t), y+v, z+q*math.sin(t)))
    faces = []
    for i in range(n):
        a, b = i*4, (i+1) % m*4
        faces += [(a+k, a+(k+1) % 4, b+(k+1) % 4, b+k) for k in range(4)]
    if not whole:
        faces += [(0, 1, 2, 3), (n*4, n*4+1, n*4+2, n*4+3)]
    shape(pts, faces, c)


def pane(x, y, z, w, h, turn, c, lean=0):
    """One face that looks out: +Y, turned clockwise from above by degrees. Windows and paint."""
    t = math.radians(turn)
    out, u = Vector((math.sin(t), math.cos(t), 0)), Vector((math.cos(t), -math.sin(t), 0))
    v = Vector((0, 0, 1))*math.cos(math.radians(lean))-out*math.sin(math.radians(lean))
    pts = [Vector((x, y, z))+u*(a*w/2)+v*(b*h/2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    face = kit.bm.faces.new([kit.bm.verts.new(p) for p in pts])
    face.normal_update()
    if face.normal.dot(out) < 0:
        face.normal_flip()
    face.material_index = list(kit.materials).index(c)


def windows(x, y, z0, z1, w, d, across, rows, c, dark=None, size=(1.3, 1.5), every=3, faces=(0, 90, 180, 270)):
    """Rows of windows round a block of w by d. Some are dark."""
    k = 0
    for turn in faces:
        t = math.radians(turn)
        wide, off = (w, d/2) if turn % 180 == 0 else (d, w/2)
        n = max(1, round(across*wide/w))
        for j in range(rows):
            z = z0+(z1-z0)*(j+.5)/rows
            for i in range(n):
                k += 1
                s = (i-(n-1)/2)*wide*.86/n
                pane(x+math.sin(t)*(off+.05)+math.cos(t)*s, y+math.cos(t)*(off+.05)-math.sin(t)*s,
                     z, size[0], size[1], turn, dark if dark and k*7 % every else c)


def pad(paint, field, edge, light, r=13):
    """A landing pad on the ground, flush."""
    plate([(r*math.cos(math.tau*i/32), r*math.sin(math.tau*i/32)) for i in range(32)], .05, field)
    circle(0, 0, r-.35, .7, .07, edge, 32)
    circle(0, 0, r-2.6, .3, .07, paint, 24, .6)
    for i in range(8):
        a = math.tau*(i+.5)/8
        box((r-.9)*math.cos(a), (r-.9)*math.sin(a), .09, .4, .4, .12, light)
    kit_settle()


def kit_settle(radius=1500):
    kit.settle(radius=radius)


def berth(wall, slab, light, trim, links=False):
    """The hangar every station has round the same deck, 60 by 48 by 14. links: with the home stations' two ways to
    their public halls through the rear, at x +-12, for walls that stand 6 m apart (home_annex.py)."""
    box(0, -1, -3.02, 62, 50, 5.96, slab)
    box(0, -1, 16.5, 62, 50, 5, slab)
    if links:                                           # as system.json `instead` has it for the server
        for x, z, w, h in ((0, 7, 17.3, 24), (-23.175, 7, 15.65, 24), (23.175, 7, 15.65, 24), (-12, 11.8, 6.7, 14.4), (12, 11.8, 6.7, 14.4),
                           (-12, -3.25, 6.7, 3.5), (12, -3.25, 6.7, 3.5)):
            box(x, -28, z, w, 8, h, wall)
    else:
        box(0, -28, 7, 62, 8, 24, wall)
    for s in sides:
        box(s*35, 0, 7, 10, 52, 26, wall)
        box(s*30.6, 24.3, 7, 1.6, 1.4, 14, trim)
    for z in (-.7, 14.7):
        box(0, 24.3, z, 60, .5, .7, light)


def save(group, key, text):
    export(group, key, text, (0, 0, 0))
