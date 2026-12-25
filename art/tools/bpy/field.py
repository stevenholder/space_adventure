"""Haven landing field, outside the north gate. Blender 4.5, metres, Z up.
blender -b --python field.py -- Field.blend

The ground pieces are written in the port's own frame (X east, Z north, see
docs/SHUTTLE.md) and exported around ORIGIN; the client's floor shader lays
them on the planet. Everything else stands on its own origin and faces +Y.
"""
import sys
import math
import random
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import station_kit as kit
from station_kit import (box, tube, finish, export, finish_kit, ivory, steel,
                         rim, ink, safety, navy, brass, warm, mint, piping)

art = Path(__file__).resolve().parents[2]
rng = random.Random(377)
tarmac = finish('Tarmac', '75777a', .61, .21)
slab = finish('Pad concrete', '9a958a', .66, .08)
gravel = finish('Yard aggregate', '6b675f', .72, .08)
paint = finish('Stencil paint', 'e9dec4', .62)
amber = finish('Stencil ochre', 'e89a27', .6)
kit.flat |= {paint, amber}
sun = finish('Signal yellow', 'ffac26', .31, light=2.1)
sand = finish('Sandstone enamel', 'd3c4a7', .53, .12)
canvas = finish('Saffron canvas', 'f3a02a', .86)
glass = finish('Smoked blue', '254354', .16, .44)
wood = finish('Packing pine', '9d6a42', .84)
red = finish('Cooperative red', 'a8402c', .47, .16)
rubber = finish('Wheel rubber', '27282b', .88)
yellow = finish('Crane enamel', 'f6b526', .41, .32)
screen = finish('Board glass', '0c1a22', .22, .3)

# The three operators, as their bases paint themselves.
finish_blue, finish_red, finish_jade = [finish(n, c, .4, light=1.2) for n, c in
                                       (('Compact lamp', '2458b8'), ('League lamp', 'bc442b'), ('Assembly lamp', '17664f'))]

# Port coordinates of the origin of the ground pieces.
ORIGIN = 0, 47
PAD = 17, 44
BERTHS = 35, 45, 55, 65      # the server's ship pads, docs/SCOUT.md


def save(key, title, *preview):
    export('field', key, title, preview or (0, 0, 0))


# ---- ground -------------------------------------------------------------
def flat(points, z, color):
    """One upward face. Points in port coordinates."""
    verts = [kit.bm.verts.new((ORIGIN[0]-x, y-ORIGIN[1], z)) for x, y in points]
    face = kit.bm.faces.new(verts)
    face.normal_update()
    if face.normal.z < 0:
        face.normal_flip()
    face.material_index = list(kit.materials).index(color)


def rect(x, y, w, d, z, color, turn=0):
    s, c = math.sin(math.radians(turn)), math.cos(math.radians(turn))
    flat([(x+a*w/2*c+b*d/2*s, y-a*w/2*s+b*d/2*c) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], z, color)


def line(a, b, w, z, color, dash=0, gap=0):
    """A painted line from a to b, whole or dashed."""
    dx, dy = b[0]-a[0], b[1]-a[1]
    length = math.hypot(dx, dy)
    # The planet is round: a longer piece would sink into the paving in the middle.
    n = max(1, round((length+gap)/(dash+gap))) if dash else math.ceil(length/3)
    step = (length+gap)/n if dash else length/n
    size = step-gap
    turn = math.degrees(math.atan2(dx, dy))
    for i in range(n):
        t = (i*step+size/2)/length
        rect(a[0]+dx*t, a[1]+dy*t, w, size, z, color, turn)


def ring(x, y, r, w, z, color, n=48, on=1., start=0, end=math.tau):
    for i in range(n):
        a = start+(end-start)*i/n
        b = a+(end-start)/n*on
        flat([(x+q*math.sin(t), y+q*math.cos(t)) for q, t in ((r-w/2, a), (r+w/2, a), (r+w/2, b), (r-w/2, b))], z, color)


def lamp(x, y, color=warm, w=.26, d=.09, turn=0):
    rect(x, y, w+.09, d+.09, .046, ink, turn)
    rect(x, y, w, d, .054, color, turn)


font = bpy.data.fonts.load(str(art.parent/'client/godot/fonts/Staatliches-Regular.ttf'))


def word(text, x, y, size, color=paint, turn=0, z=.05):
    """Stencilled lettering, upright for whoever walks north (turn 0)."""
    curve = bpy.data.curves.new(text, 'FONT')
    curve.body, curve.size, curve.font, curve.resolution_u = text, size, font, 1
    curve.align_x, curve.align_y = 'CENTER', 'CENTER'
    obj = bpy.data.objects.new(text, curve)
    mesh = obj.to_mesh()
    s, c = math.sin(math.radians(turn)), math.cos(math.radians(turn))
    pts = [(x-(p.co.x*c+p.co.y*s), y+(p.co.y*c-p.co.x*s)) for p in mesh.vertices]
    for face in mesh.polygons:
        try:
            flat([pts[i] for i in face.vertices], z, color)
        except ValueError:
            pass
    obj.to_mesh_clear()


# Slabs. One grid with the port's own apron (2.4 m), so the joints run through the gate.
T = 2.4


def ground(i, j):
    """The finish of the slab at column i (x 2.4 i), row j (z 20.8 + 2.4 j), or None."""
    x, z = T*i, 20.8+T*j
    if j <= 0:
        # Fills the port's apron up to the three gates.
        return tarmac if j == 0 and abs(i) <= 4 or abs(i) in (3, 4) else None
    pad = max(abs(x-PAD[0]), abs(z-PAD[1]), (abs(x-PAD[0])+abs(z-PAD[1]))*.72)
    if 3 <= i <= 12 and (pad < 12.6 or j < 13 and i > 7):
        return slab
    if abs(i) <= 3:
        return tarmac
    if i == 13:
        return slab if 7 <= j <= 11 else None  # where the ground power stands
    if i > 0 and (j <= 5 and i <= 12):
        return tarmac
    if i < 0 and -12 <= i and j <= 15:
        return gravel
    return None


cells = {(i, j): ground(i, j) for i in range(-12, 14) for j in range(-1, 24) if ground(i, j)}
for (i, j), c in cells.items():
    x, z = T*i, 20.8+T*j
    odd = rng.random()
    rect(x, z, T-.012, T-.012, .029, rim if odd < .07 and c == tarmac else tarmac if .93 < odd and c == gravel else c)
    # A lip only where the paving ends.
    for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if (i+a, j+b) in cells or j <= 0:
            continue
        px, pz = x+a*T/2, z+b*T/2
        ends = [(px-b*T/2, pz-a*T/2), (px+b*T/2, pz+a*T/2)]
        low = [(px-b*T/2+a*.3, pz-a*T/2+b*.3), (px+b*T/2+a*.3, pz+a*T/2+b*.3)]
        verts = [kit.bm.verts.new((ORIGIN[0]-u, v-ORIGIN[1], h)) for (u, v), h in
                 ((ends[0], .029), (ends[1], .029), (low[1], -.09), (low[0], -.09))]
        face = kit.bm.faces.new(verts)
        face.normal_update()
        if face.normal.z < 0:
            face.normal_flip()
        face.material_index = list(kit.materials).index(ink)
save('deck', 'Paving of the landing field on the port grid')

# Row of player ships: four berths, a walkway left free on both sides. The marks are cut to the scout (docs/SCOUT.md):
# 9.1 m from nose to tail, 7.6 m from tip to tip, and its three shoes where the ship really sets them down.
SHOES = (0, 2.95), (1.62, -1.45), (-1.62, -1.45)
for k, z in enumerate(BERTHS):
    for s in (-1, 1):
        x = 4.2*s
        for e in (-1, 1):
            end = z+4.72*e
            line((x, end), (x, end-1.9*e), .16, .042, brass)
            line((x+.08*s, end), (x-1.3*s, end), .16, .042, brass)
        # The number for whoever walks along the row.
        word(str(k+1), 5.6*s, z, 2.1)
        lamp(x, z, sun, .1, .3)
    for x, y in SHOES:
        # A dark field with a white edge, and the line the front of the shoe comes to.
        rect(x, z+y, 1, 1.24, .034, paint)
        rect(x, z+y, .88, 1.12, .038, ink)
        rect(x, z+y+.41, .66, .1, .042, amber)
    line((0, z-4.3), (0, z+2.1), .14, .036, paint, .8, .5)
    flat([(-.4, z+3.78), (.4, z+3.78), (0, z+4.5)], .036, paint)
for s in (-1, 1):
    # The edge of the row, open where the cart lane crosses it.
    line((8.1*s, 31.4), (8.1*s, 77), .13, .036, paint)
    line((7.85*s, 31.4), (7.85*s, 77), .06, .036, paint)
    for j in range(15):
        lamp(8.1*s, 33+3*j, warm, .09, .28)
for j in range(8):
    rect(-7+2*j, 74.6, .8, 1.9, .036, paint)
save('row', 'Four marked berths for player ships, with edge lights')

# Footpaths from the gate, one to the shuttle and one to the yard, and the cart lane.
for s, way in ((1, [(8, 23.2), (9.6, 25.2), (13.6, 26), (16.4, 28.7)]), (-1, [(8, 23.2), (8, 25.6), (8.4, 28)])):
    legs = [(b[0]-a[0], b[1]-a[1]) for a, b in zip(way, way[1:])]
    legs = [(x/math.hypot(x, y), y/math.hypot(x, y)) for x, y in legs]
    for t in (-.95, .95):
        # Mitred, so the borders meet at the bends.
        edge = []
        for k, (x, y) in enumerate(way):
            a, b = legs[max(0, k-1)], legs[min(k, len(legs)-1)]
            nx, ny = a[1]+b[1], -(a[0]+b[0])
            q = t/((nx*nx+ny*ny)/2)
            edge.append((s*(x+nx*q), y+ny*q))
        for a, b in zip(edge, edge[1:]):
            line(a, b, .12, .037, paint)
            n = max(1, round(math.dist(a, b)/2.4))
            for i in range(n):
                u = (i+.5)/n
                lamp(a[0]+(b[0]-a[0])*u, a[1]+(b[1]-a[1])*u, warm, .09, .28, math.degrees(math.atan2(b[0]-a[0], b[1]-a[1])))
    for a, b in zip(way, way[1:]):
        d = math.dist(a, b)
        n = max(1, round(d/1.9))
        r = math.atan2(s*(b[0]-a[0]), b[1]-a[1])
        for i in range(n):
            u = (i+.5)/n
            x, y = s*(a[0]+(b[0]-a[0])*u), a[1]+(b[1]-a[1])*u
            tip = lambda p, q: (x+p*math.cos(r)+q*math.sin(r), y-p*math.sin(r)+q*math.cos(r))
            flat([tip(-.4, -.3), tip(0, .1), tip(0, .36), tip(-.4, -.04)], .04, amber)
            flat([tip(.4, -.3), tip(0, .1), tip(0, .36), tip(.4, -.04)], .04, amber)
word('SHUTTLE', 11.2, 27.75, .95)
word('CARGO', -10.9, 26.5, .8)
for y in (28.72, 31.28):
    line((-9, y), (8.4, y), .14, .038, amber, 1.1, .55)
    line((8.9, y), (14.6, y), .14, .038, amber)
for x in (-7.7, -5.6, 5.6, 7.7, 9.9, 12.1):       # clear of berth 1, whose tail end lies across the lane
    for t in (-1, 1):
        flat([(x-.5, 30+.75*t), (x-.1, 30+.75*t), (x+.5, 30), (x+.1, 30)], .038, amber)
for x in (-2.6, 0, 2.6):
    lamp(x, 28.72, warm)
    lamp(x, 31.28, warm)
save('ways', 'Lit footpaths from the gate and the cart lane across the ship row')

# The shuttle pad. Its ring is the edge of what must stay clear.
x, z = PAD
ring(x, z, 10.55, .2, .037, brass, 56, .72)
ring(x, z, 10.95, .07, .037, paint, 64)
ring(x, z, 4.6, .12, .037, paint, 40)
for k in range(24):
    a = math.tau*k/24
    if abs(a-math.pi) < .3:
        continue
    px, pz = x+10.95*math.sin(a), z+10.95*math.cos(a)
    rect(px, pz, .34, .34, .046, ink, math.degrees(a))
    rect(px, pz, .22, .22, .056, sun, math.degrees(a))
for s in (-1, 1):
    rect(x+1.45*s, z, .62, 4.6, .037, paint)
    # Guides for the skids, and the lead-out lights ahead of the nose.
    line((x+4.6*s, z-7.4), (x+4.6*s, z-4.9), .16, .037, amber)
    line((x+4.6*s, z+4.9), (x+4.6*s, z+7.4), .16, .037, amber)
    line((x+2.05*s, z-10.2), (x+2.05*s, z-13), .16, .038, amber)
    word('KEEP CLEAR', x+6.1*s, z-9.9 if s < 0 else z-9.9, .62)
rect(x, z, 2.4, .62, .037, paint)
for j in range(4):
    lamp(x, z+6+1.2*j, mint, .5, .1)
flat([(x-.6, z+9), (x+.6, z+9), (x, z+10)], .037, amber)
for j in range(6):
    # Hatching under the end of the ramp.
    u = x-1.75+.6*j
    flat([(u, z-12.7), (u+.28, z-12.7), (u+.62, z-11.9), (u+.34, z-11.9)], .038, amber)
for j in range(5):
    for s in (-1, 1):
        lamp(x+2.35*s, z-12.9+.55*j, warm, .1, .3)
word('HAVEN STATION SHUTTLE', x, z-14, .74)
save('pad', 'Shuttle pad: clear ring, ramp foot and lead-out lights')

# Staging yard: six numbered bays on an aisle, all paint.
for k in range(6):
    x = -13.5 if k < 3 else -23.7
    z = 36+6*(k % 3)
    s = 1 if k < 3 else -1       # the side away from the aisle
    for a in (-1, 1):
        for b in (-1, 1):
            cx, cz = x+2.7*a, z+2.4*b
            line((cx+.07*a, cz), (cx-1.5*a, cz), .15, .037, paint)
            line((cx, cz), (cx, cz-1.4*b), .15, .037, paint)
            rect(x+1.95*a, z+1.65*b, .3, .3, .037, ink)
            rect(x+1.95*a, z+1.65*b, .12, .12, .043, brass)
    # A crate seen from above: this is where freight stands.
    for a in (-1, 1):
        line((x+.45*s+1.05*a, z-1.12), (x+.45*s+1.05*a, z+1.12), .09, .037, amber)
        line((x+.45*s-1.05, z+1.08*a), (x+.45*s+1.05, z+1.08*a), .09, .037, amber)
        line((x+.45*s+.4*a, z-1.04), (x+.45*s+.4*a, z+1.04), .06, .037, amber)
    word('%02d' % (k+1), x-1.75*s, z, 1.25)
    lamp(x-2.7*s, z, mint, .1, .5)
for s in (-1, 1):
    for z in (32.7, 51.3):
        line((-18.6+2.05*s, z), (-18.6+2.05*s, z+(-1.4 if z < 40 else 1.8)), .13, .037, amber)
    line((-18.6+2.05*s, 33.2), (-18.6+2.05*s, 50.8), .1, .037, amber, .9, .7)
for y in (28.72, 31.28):
    line((-9.9, y), (-16.4 if y > 30 else -26, y), .14, .037, amber)
for z in (32.4, 41.8, 48):
    flat([(-19, z), (-18.2, z), (-18.6, z+.9)], .037, amber)
word('STAGING', -13.4, 32.3, 1.05)
word('EMPTY BAYS   READY FOR FREIGHT', -23.4, 32.3, .52, amber)
save('bays', 'Six numbered freight staging bays with tie-down points')

# Pad 02, for the three lines to the bases, and the paving round it.
PAD2 = 20, 68
more = {(i, j) for i in range(4, 14) for j in range(12, 24) if (i, j) not in cells and (i < 13 or 16 < j < 23)}
for i, j in more:
    x, z = T*i, 20.8+T*j
    rect(x, z, T-.012, T-.012, .029, slab if abs(z-PAD2[1]) < 7.5 and x > 8 else tarmac)
    for a, b in ((1, 0), (0, 1), (0, -1)):
        if (i+a, j+b) in cells or (i+a, j+b) in more:
            continue
        px, pz = x+a*T/2, z+b*T/2
        flat([(px-b*T/2, pz-a*T/2), (px+b*T/2, pz+a*T/2), (px+b*T/2+a*.3, pz+a*T/2+b*.3), (px-b*T/2+a*.3, pz-a*T/2+b*.3)], .02, ink)
x, z = PAD2
# The box it needs, open on the side of the ramp.
low, high, back, front = z-6.4, z+6.4, x-11.2, x+9.8
for a, b in (((back, low), (front-1.6, low)), ((back, high), (front-1.6, high)), ((front, low+1.6), (front, high-1.6)),
             ((front-1.6, low), (front, low+1.6)), ((front-1.6, high), (front, high-1.6))):
    line(a, b, .2, .037, brass, 1.5, .5)
for s in (-1, 1):
    for j in range(8):
        lamp(back+1.2+2.6*j, z+6.75*s, sun, .28, .1)
ring(x, z, 4.6, .12, .037, paint, 40)
ring(x, z, 4.95, .3, .037, amber, 40, .5)
word('02', x+.2, z, 4.4, paint, -90, .038)
for s in (-1, 1):
    line((x-7.4, z+4.6*s), (x-5.2, z+4.6*s), .16, .037, amber)
    line((x+5.2, z+4.6*s), (x+7.4, z+4.6*s), .16, .037, amber)
    line((x-10.4, z+2.05*s), (x-11.8, z+2.05*s), .16, .038, amber)
    for j in range(4):
        lamp(x-11.9+.55*j, z+2.35*s, warm, .3, .1)
for j in range(3):
    lamp(x+5.9+1.1*j, z, mint, .1, .5)
flat([(x+8.6, z-.5), (x+8.6, z+.5), (x+9.4, z)], .037, amber)
for j in range(6):
    u = z-1.75+.6*j
    flat([(x-11.75, u), (x-11.75, u+.28), (x-11.1, u+.62), (x-11.1, u+.34)], .038, amber)
word('BREAKWATER   KILN   CANOPY', x-8.3, z+.1, .5, paint, -90)
save('pad2', 'Pad 02 for the shuttles to the bases, with its paving')

# From the shuttle gate along the ship row to pad 02.
for j in range(9):
    y = 27.2+4.4*j+(4.4 if j else 0)
    for s in (-1, 1):
        flat([(7.05+.42*s, y-.3), (7.05, y+.1), (7.05, y+.36), (7.05+.42*s, y-.04)], .041, paint)
word('02', 7.05, 28.1, .9)
word('PAD 02', 7.0, 65.2, .62)
line((7.05, 66.2), (7.05, 67.6), .14, .041, paint)
flat([(7.05, 67.4), (7.05, 68.6), (7.9, 68)], .041, paint)
save('way2', 'Painted way along the ship row to pad 02')

# ---- standing pieces ----------------------------------------------------
def pole(x, y, a, b, r, c, n=10):
    tube([(x, y, a), (x, y, b)], r, c, n)


# Lamp mast. Two hooded heads over a braced foot.
box(0, 0, .16, .74, .74, .5, ink, .05)
box(0, 0, .46, .5, .5, .14, brass, .02)
box(0, 0, 2.7, .2, .2, 4.7, steel, .03)
for z in (1.15, 1.3, 1.45):
    box(0, 0, z, .235, .235, .07, brass)
for s in (-1, 1):
    tube([(0, 0, 4.5), (s*.55, 0, 5.02), (s*.95, 0, 5.05)], .055, steel, 8)
    box(s*1.1, 0, 5.08, .92, .42, .16, ivory, .035, roll=s*8)
    box(s*1.1, 0, 4.985, .74, .28, .06, warm, roll=s*8)
    box(s*.2, 0, .8, .09, .3, .6, steel, roll=-s*18)
box(0, 0, 5.16, .3, .3, .2, ink, .02)
box(0, 0, 5.31, .11, .11, .13, sun)
save('lamp', 'Twin-headed field lamp mast', -34, 0, 0)

# Knee-high path light.
box(0, 0, .12, .34, .34, .3, ink, .03)
box(0, 0, .52, .2, .2, .68, ivory, .03)
box(0, 0, .79, .225, .225, .11, warm)
box(0, 0, .91, .27, .27, .1, steel, .02)
box(0, 0, .36, .215, .215, .06, brass)
save('light', 'Knee-high path light', -32, 0, 0)

# Departures board of the station's line: a head on the wall pier between the field
# gate and the shuttle gate, resting on the heads of both, with a face to either side.
box(0, 0, 2.2, 1.3, 1.5, 4.3, sand, .05)
box(0, 0, .36, 1.42, 1.66, .9, steel, .05)
box(0, 0, 2.32, 1.34, 1.56, .15, brass)
box(0, 0, 4.42, 5.9, 1.36, .24, rim, .03)
box(0, 0, 5.36, 5.6, 1.1, 1.8, steel, .05)
box(0, 0, 6.34, 5.9, 1.5, .18, rim, .03)
box(0, 0, 6.46, 5.6, 1.3, .1, ink)
for s in (-1, 1):
    for i in range(5):
        box(0, s*.77, 1.3+.13*i, .6, .05, .05, ink)
    box(0, s*.77, 3.5, .5, .05, .9, mint)
    for t in (-1, 1):
        box(t*2.66, s*.57, 5.36, .34, .2, 1.74, sand, .03)
        box(t*2.66, s*.68, 5.4, .06, .03, 1.1, mint)
    box(0, s*.56, 5.94, 4.96, .1, .54, navy)
    box(0, s*.56, 5.08, 4.96, .1, 1.06, screen)
    box(0, s*.6, 5.64, 4.96, .07, .05, brass)
    box(0, s*.72, 6.26, 5.3, .36, .08, steel)
    box(0, s*.76, 6.21, 4.6, .18, .05, warm)
for x in (-2.2, 2.2):
    box(x, 0, 6.58, .26, .26, .16, ink)
    box(x, 0, 6.72, .15, .15, .13, sun)
save('departures', 'Two-sided departures board between two wall gates', -38, 8, 0)

# The lines to the bases, built into the north wall beside the causeway gate: two
# wall bays raised to twice the height, in the wall's own panels, trim and lamps
# (haven.py "wall"), with the rows sunk between two buttresses. The wall runs
# through it; +Y looks at the port. x is mirrored on import.
W = 8.7
box(0, 0, 4.14, W-.3, .9, 2.12, steel)       # above the wall
box(0, 0, 5.24, W, 1.3, .2, rim)
box(0, 0, 5.38, W-.3, 1.1, .1, ink)
for x in (-W/2+.25, W/2-.25):                       # the buttresses, as on the gate
    for y, d in ((.66, .52), (-.62, .4)):
        box(x, y, 2.6, .5, d, 5.2, sand)
        box(x, y, .34, .62, d+.12, .86, steel)
        box(x, y, 2.32, .54, d+.05, .15, brass)
        box(x, y, 4.98, .56, d+.07, .2, steel)
    box(x, .93, 3.4, .07, .04, 1.5, mint)
    box(x, .93, 1.45, .3, .05, .6, ink)
    for j in range(4):
        box(x, .97, 1.26+.13*j, .24, .03, .045, rim)
# Front: a plinth in the wall's rhythm, three rows and the title under a hood.
for i in range(8):
    x = (i-3.5)*1.02
    box(x, .57, .74, .98, .24, .6, sand)
    box(x, .57, .28, .98, .28, .32, rim)
box(0, .62, 1.1, W-1, .2, .1, brass)
box(0, .58, 1.21, W-1, .2, .14, ink)
box(0, .47, 3.05, W-1, .1, 3.9, ink)
box(0, .6, 4.62, W-1.06, .2, .66, navy)
box(0, .66, 4.245, W-1.06, .1, .06, brass)
for j in range(3):
    z = 3.72-1.*j
    box(0, .6, z, W-1.06, .2, .9, screen)  # over the hatches of the wall
    box(W/2-.63, .7, z, .14, .08, .78, (finish_blue, finish_red, finish_jade)[j])
box(0, .86, 5.1, W, .62, .1, steel)
box(0, .92, 5.03, W-1.2, .24, .05, warm)
# Back: the wall's outer panels, one storey more, and its amber strip.
for i in range(8):
    x = (i-3.5)*1.02
    box(x, -.48, 4.1, .98, .1, 1.86, sand)
    box(x, -.53, 3.42, .98, .035, .14, brass)
for x in (-2.55, 0, 2.55):
    box(x, -.55, 4.35, .7, .1, .62, steel)
    for i in range(4):
        box(x, -.62, 4.16+i*.12, .5, .04, .05, ink)
for x in (-3.2, 3.2):
    box(x, 0, 5.5, .26, .26, .16, ink)
    box(x, 0, 5.64, .15, .15, .13, sun)
save('lines', 'Two raised wall bays with a row for each line to the bases', -38, 14, 0)

# Waiting shelter. Open to the ramp, glazed at the back and one end.
for s in (-1, 1):
    for y in (-1.3, 1.1):
        box(s*3.2, y, .2, .4, .4, .56, ink, .04)
        box(s*3.2, y, 1.5, .16, .16, 2.7, steel, .02)
        box(s*3.2, y, 1.02, .19, .19, .16, brass)
    box(s*3.2, -.1, 2.84, .2, 2.7, .2, steel)
    tube([(s*3.2, 1.1, 2.1), (s*3.2, 1.75, 2.78)], .05, brass, 6)
box(0, -.02, 3.0, 7.1, 3.66, .13, ivory, .04, roll=0, tilt=4)
box(0, -.02, 3.1, 6.5, 3.1, .1, sand, tilt=4)
for i in range(4):
    box(-3+2*i, -.02, 3.17, .09, 3.3, .1, steel, tilt=4)
box(0, 1.82, 3.12, 7.16, .12, .34, canvas, .02)
box(0, .3, 2.88, 5.6, .2, .06, warm)
for i in range(4):
    x = -2.37+1.58*i
    box(x, -1.3, 1.62, 1.44, .05, 1.66, glass)
    box(x, -1.3, .42, 1.5, .1, .62, sand, .02)
    if i:
        box(x-.79, -1.3, 1.5, .08, .12, 2.6, steel)
for z in (.76, 2.48):
    box(0, -1.3, z, 6.3, .12, .07, brass)
box(-3.2, -.1, .42, .1, 2.2, .62, sand, .02)
# Two benches with slatted timber seats.
for s in (-1, 1):
    x = 1.55*s
    for j in range(3):
        box(x, -.98+.19*j, .47, 2.7, .16, .055, wood, .01)
    for j in range(2):
        box(x, -1.12, .72+.2*j, 2.7, .045, .15, wood, .01, tilt=-8)
    for t in (-1, 1):
        box(x+1.12*t, -.8, .22, .1, .5, .46, ink)
box(2.86, .55, .4, .42, .42, .8, navy, .04)
box(2.86, .55, .82, .46, .46, .07, steel)
save('shelter', 'Waiting shelter with benches', -44, 0, 0)

# Portal over the lane into the yard.
for s in (-1, 1):
    x = 3.05*s
    box(x, 0, .3, .72, .9, .78, ink, .06)
    box(x, 0, .72, .6, .78, .1, brass)
    for t in (-1, 1):
        box(x, .27*t, 2.6, .16, .16, 4.2, yellow, .02)
        for j in range(4):
            box(x, 0, 1.35+.82*j, .09, .62, .09, steel, tilt=38*(-1)**j)
    box(s*2.5, 0, 4.12, 1.2, .3, .16, steel, roll=s*40)
    box(x, .5, 1.5, .34, .04, .9, ink)
    for j in range(3):
        box(x, .525, 1.22+.27*j, .3, .02, .1, yellow, roll=-28*s)
box(0, 0, 4.78, 6.9, .62, .2, steel, .03)
box(0, 0, 5.32, 5.5, .3, 1.1, ink, .06)
for s in (-1, 1):
    box(0, s*.16, 5.32, 5.3, .06, .94, navy, .02)
    box(0, s*.2, 5.82, 5.3, .05, .06, brass)
    box(0, s*.2, 4.82, 5.3, .05, .06, brass)
    box(s*1.55, 0, 4.65, 1.5, .24, .06, warm)
    box(s*3.05, 0, 5.02, .22, .22, .28, ink)
    box(s*3.05, 0, 5.22, .16, .16, .14, sun)
save('portal', 'Freight yard portal with signboard', -52, 0, 0)


# Freight containers. The shuttle rack takes cases; these come by road.
def freight(x, y, z, c, w=3.4, d=1.7, h=1.7):
    box(x, y, z+h/2, w-.1, d-.1, h-.1, c)
    for s in (-1, 1):
        for t in (-1, 1):
            box(x+s*(w/2-.06), y+t*(d/2-.06), z+h/2, .13, .13, h, steel)
        for t in (0, 1):
            box(x, y+s*(d/2-.05), z+.07+t*(h-.14), w, .12, .13, steel)
            box(x+s*(w/2-.05), y, z+.07+t*(h-.14), .12, d, .13, steel)
        n = 9
        for j in range(n):
            u = x-w/2+.32+(w-.64)*j/(n-1)
            if abs(u-x) > .5:
                box(u, y+s*(d/2-.045), z+h/2, .15, .07, h-.3, c)
        box(x, y+s*(d/2-.02), z+h/2, .82, .05, .62, ivory)
        box(x-.22, y+s*(d/2-.0), z+h/2, .2, .03, .4, c)
        for t in (-1, 1):
            box(x+s*(w/2-.0), y+t*.2, z+h/2, .05, .05, h-.34, rim)
            box(x+s*(w/2+.01), y+t*.2, z+h*.45, .05, .2, .07, brass)


for key, c in (('red', red), ('sand', sand), ('navy', navy)):
    freight(0, 0, 0, c)
    save('freight.'+key, 'Freight container, '+key, -60, 3*('red', 'sand', 'navy').index(key), 0)


# The hard cases the shuttle carries: graphite, with ochre latches.
def case(x, y, z, w=.84, d=.62, h=.5):
    box(x, y, z+h/2, w, d, h, ink, .03)
    box(x, y, z+h*.68, w+.02, d+.02, .035, rim)
    for s in (-1, 1):
        box(x+s*w*.28, y+d/2, z+h*.6, .1, .05, .2, brass)
        box(x+s*w*.28, y, z+h/2, .075, d+.03, h+.02, steel)


for s in (-1, 0, 1):
    for t in (-1, 1):
        box(s*2.5, t*.5, 1.42, .1, .1, 2.84, navy)
    box(s*2.5, 0, .1, .22, 1.24, .12, brass)
    for z in (.9, 2.2):
        box(s*2.5, 0, z, .06, 1.0, .06, steel, tilt=42)
for k, z in enumerate((.42, 1.42, 2.42)):
    for t in (-1, 1):
        box(0, t*.5, z, 5.1, .07, .13, yellow)
    box(0, 0, z+.07, 5, 1.02, .03, steel)
    for j in range(5):
        x = -2.02+1.01*j
        if (k, j) in ((0, 3), (1, 1), (2, 0), (2, 3), (2, 4)):
            continue
        case(x, 0, z+.085)
save('rack', 'Freight rack with shuttle cases', -66, 0, 0)

# Straddle carrier: walks a container over the bays.
for s in (-1, 1):
    x = 2.75*s
    box(x, 0, .92, .5, 4.6, .42, yellow, .03)
    box(x, 0, 1.15, .42, 4.3, .07, steel)
    for y in (-1.75, 1.75):
        tube([(x-.24, y, .52), (x+.24, y, .52)], .52, rubber, 12)
        tube([(x-.26, y, .52), (x+.26, y, .52)], .27, yellow, 10)
        box(x, y, 1.08, .56, 1.1, .1, ink)
    for y in (-1.5, 1.5):
        box(x, y, 3.1, .34, .42, 4.1, yellow, .03)
        box(x+.18*s, y, 3.1, .03, .2, 3.9, steel)
    box(x, 0, 5.2, .42, 4.1, .44, yellow, .04)
    for y, a in ((-.75, 33), (.75, -33)):
        box(x, y, 4.45, .1, .12, 1.75, steel, tilt=a)
    for j in range(4):
        box(x+.262*s, -1.2+.8*j, .92, .02, .36, .2, ink, tilt=28)
    for y in (-2.32, 2.32):
        box(x, y, .98, .3, .05, .13, warm)
for y in (-1.5, 1.5):
    box(0, y, 5.36, 5.9, .4, .42, yellow, .04)
    box(0, y, 5.13, 5.3, .22, .05, warm)
box(0, 0, 5.5, 1.7, 2.7, .5, steel)
box(0, .35, 5.86, 1.2, 1.3, .3, ink, .03)
tube([(-.7, -.8, 5.95), (.7, -.8, 5.95)], .27, brass, 10)
for x in (-1.35, 1.35):
    for y in (-.62, .62):
        tube([(x*.45, y, 5.3), (x, y, 4.5)], .025, ink, 5)
box(0, 0, 4.42, 3.3, 1.5, .16, brass, .02)
for x in (-1.5, 1.5):
    box(x, 0, 4.4, .24, 1.8, .24, ink)
# Cab, hung under the top beam on the aisle side.
box(2.0, 2.02, 4.5, 1.05, .95, .5, ivory, .04)
box(2.0, 2.02, 4.98, .98, .88, .55, glass, .03)
box(2.0, 2.02, 5.28, 1.12, 1.02, .1, yellow)
for i in range(5):
    box(3.03, 1.5, 1.35+.7*i, .06, .42, .05, rim)
box(0, 0, 6.05, .14, .14, .14, sun)
save('carrier', 'Straddle carrier with spreader and cab', -76, 0, 0)

# Ground power and coolant for the shuttle, with hoses on hooks.
box(0, 0, .13, 2.5, 1.1, .38, ink, .05)
box(-.5, 0, .98, 1.3, .92, 1.4, ivory, .05)
box(-.5, 0, 1.72, 1.4, 1.02, .12, red, .02)
box(-.5, .47, 1.28, .96, .05, .46, screen)
box(-.72, .5, 1.3, .34, .03, .24, mint)
for j in range(4):
    box(-.5, .475, .5+.1*j, .96, .04, .045, steel)
tube([(.72, -.22, .32), (.72, -.22, 1.75)], .3, red, 12)
tube([(.72, -.22, 1.72), (.72, -.22, 1.86)], .17, steel, 10)
for z in (.62, 1.4):
    tube([(.72, -.22, z), (.72, -.22, z+.08)], .315, steel, 12)
for j in range(2):
    tube([(.72+.3*math.cos(math.tau*i/14), .32+.1*j, .95+.3*math.sin(math.tau*i/14)) for i in range(15)], .045, brass if j else ink, 6)
tube([(-1.02, .3, 1.76), (-1.02, .3, 2.45)], .035, steel, 6)
box(-1.02, .3, 2.5, .13, .13, .14, sun)
save('service', 'Ground power and coolant unit', -84, 0, 0)

# Windsock, so that a pilot can see it from the air.
box(0, 0, .12, .7, .7, .34, ink, .05)
tube([(0, 0, .2), (0, 0, 5.6)], .065, ivory, 8)
for z in (2.2, 3.4, 4.6):
    tube([(0, 0, z), (0, 0, z+.5)], .075, red, 8)
box(0, 0, 5.68, .13, .13, .16, sun)
rings = []
for j in range(7):
    u = j/6
    rings.append((.12+2.5*u, 5.3-.5*u*u, .34-.17*u))
for j, (a, b) in enumerate(zip(rings, rings[1:])):
    pts = [(p[0], p[2]*math.cos(math.tau*k/10), p[1]+p[2]*math.sin(math.tau*k/10)) for p in (a, b) for k in range(10)]
    kit.shape(pts, [(k, (k+1) % 10, 10+(k+1) % 10, 10+k) for k in range(10)], canvas if j % 2 == 0 else ivory)
save('windsock', 'Windsock on a banded mast', -88, 0, 0)
finish_kit()
