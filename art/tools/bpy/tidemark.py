"""Tidemark's capital and its station: the Breakwater Compact's harbour city.
Blender 4.5 -b --python art/tools/bpy/tidemark.py
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from station_kit import (box, tube, shaft, finish, finish_kit, plate, strip, circle, settle,
                         ivory, rim, steel, ink, brass, safety, mint)
from city_kit import (bar, pole, extrude, tier, lathe, hoop, pane, windows, pad, berth, save, sides)

blue = finish('Coastguard cobalt', '2458b8', .32, .33)
seal = finish('Deep blue trim', '192f50', .33, .28)
glass = finish('Solar glass', '244560', .17, .44)
glow = finish('Cabin lights', 'ffae43', .22, light=2.8)
grit = finish('Salt granite', '64656a', .84)
tarmac = finish('Tarmac', '676970', .34, .19)
white = finish('Deck markings', 'e7e2cf', .66)
sand = finish('Sandstone enamel', 'd3c4a7', .53, .12)


def out(key, text): save('tidemark', key, text)


def arch(x, y, z, s, turn=0):
    """The Compact's mark: a solid lintel over an arch."""
    d = -1 if turn else 1
    box(x, y, z+.72*s, 2.3*s, .1, .36*s, blue)
    for k in sides:
        box(x+k*.76*s, y, z-.1*s, .5*s, .1, 1.3*s, blue)
        box(x+k*.42*s, y, z+.4*s, .5*s, .1, .24*s, blue, roll=k*38*d)


def beacon(x, y, z, s=1.):
    lathe(x, y, [(2.1*s, z), (2.1*s, z+.7*s)], steel, 10, False)
    lathe(x, y, [(1.35*s, z+.7*s), (1.35*s, z+3*s)], glow, 10, False)
    lathe(x, y, [(2*s, z+3*s), (1.6*s, z+3.8*s), (.3*s, z+4.6*s)], blue, 10, False)
    for i in range(5):
        a = math.tau*i/5
        bar((x+1.7*s*math.cos(a), y+1.7*s*math.sin(a), z+.6*s), (x+1.7*s*math.cos(a), y+1.7*s*math.sin(a), z+3.1*s), .11*s, ink, 4)


def rail(x0, x1, y, z):
    for i in range(3):
        box(x0+(x1-x0)*i/2, y, z+.5, .1, .1, 1, brass)
    box((x0+x1)/2, y, z+1, abs(x1-x0), .1, .1, brass)


# The floodgate citadel. One drives and walks through between the pylons.
for s in sides:
    tier(s*17, 0, -1.5, 31, 17, 19, 11, 14, ivory)
    tier(s*17, 0, -1.5, 2.2, 17.8, 19.8, 17.2, 19.2, steel)
    tier(s*17, 0, 7.2, 9.4, 16, 18.1, 15.6, 17.7, blue)
    tier(s*17, 0, 40, 46, 11.6, 13.4, 8, 10, ivory)
    beacon(s*17, 0, 46, 1.35)
    for k in sides:
        for j in range(4):
            box(s*17, k*(8.55-.42*j), 13.2+j*4.3, 6.8, .7, 1.5, seal)
            pane(s*17, k*(8.95-.42*j), 13.2+j*4.3, 6, .9, 0 if k > 0 else 180, glow)
        box(s*17, k*9.6, 3.4, 4.2, 1.1, 5.6, steel)
        pane(s*17, k*10.2, 3.1, 3.2, 4.4, 0 if k > 0 else 180, glass)
        pane(s*17, k*10.2, 5.7, 3.2, .3, 0 if k > 0 else 180, glow)
        box(s*24.4, k*4.6, 15, 1.3, 1.2, 30, rim, roll=s*-5.2)
box(0, 0, 35.4, 47, 15.4, 9.6, ivory, .6)
box(0, 0, 40.6, 49, 16.6, 1.5, blue)
box(0, 0, 30.4, 24, 13, 1, ink)
for i in range(5):
    box((i-2)*4.2, 0, 29.8, 2, 10, .3, glow)
for k in sides:
    for i in range(11):
        pane((i-5)*3.1, k*7.76, 33.4, 2.2, 1.6, 0 if k > 0 else 180, glow if i % 3 else glass)
    arch(0, k*7.85, 37.2, 2.3, k < 0)
    rail(-22, 22, k*7.6, 41.3)
# The gate itself, drawn up under the lintel.
for i in range(8):
    box(0, -5.6, 22.8+i*.94, 21.5, .8, .74, steel if i % 2 else rim)
box(0, -5.6, 22, 21.5, 1.1, .7, brass)
tier(0, -1, 41.4, 49, 15, 10, 12, 8, ivory)
windows(0, -1, 43, 47.5, 13.6, 9.2, 6, 1, glow, size=(1.5, 1.7))
box(0, -1, 49.4, 13.4, 9.4, .8, blue)
for s in sides:
    pole(s*3.6, -1, 49.8, 7, .22, steel, 6)
hoop(0, -1, 53, 2.2, .3, .4, rim, 10)
out('citadel', 'Floodgate citadel, the Compact assembly over the harbour gate')

# Harbour tower in three set-back slabs.
z = -1.5
for i, (w, d, h) in enumerate([(20, 16, 21.5), (15.5, 12.5, 18), (11, 9.5, 14)]):
    tier(0, 0, z, z+h, w, d, w-.8, d-.8, ivory if i != 1 else sand)
    box(0, 0, z+h, w+.7, d+.7, 1.1, blue)
    windows(0, 0, max(z, 4.5)+.4, z+h-1.4, w-.05, d-.05, 6-i, (5, 5, 4)[i], glow, glass, (1.6, 1.5), 3)
    for s in sides:
        box(s*(w/2-.4), 0, z+h/2, 1.3, 2.6, h-.3, steel)
    z += h
box(0, 7.9, 2.2, 7, 2.2, 5.4, steel)
box(0, 8.6, 5, 9, 3.4, .5, blue)
pane(0, 9.05, 2, 5.4, 3.7, 0, glow)
beacon(-2.4, 0, z+.4)
beacon(2.4, 0, z+.4)
out('tower', 'Stepped harbour tower with twin beacons')

# Terraced flats.
tier(0, 0, -1.2, 12, 23, 12, 22, 11, ivory)
tier(0, 0, -1.2, 1.1, 23.5, 12.5, 23.3, 12.3, grit)
box(0, 0, 12.2, 23, 12, .8, blue)
tier(-3.6, -.8, 12.4, 16.8, 13, 8.6, 12.4, 8, sand)
box(-3.6, -.8, 17, 13.3, 9, .5, seal)
windows(-3.6, -.8, 13, 16.6, 12.85, 8.5, 5, 1, glow, glass, (1.5, 1.4), 2)
for k in sides:
    for j in range(3):
        box(0, k*6.2, 3.5+3.4*j, 19.6, 1.7, .26, steel)
        box(0, k*7, 4.1+3.4*j, 19.6, .14, 1, white if j % 2 else blue)
        for i in range(7):
            pane((i-3)*2.8, k*(5.94-.12*j), 5.1+3.4*j, 1.7, 1.9, 0 if k > 0 else 180, glow if (i*5+j*3+k) % 4 < 2 else glass)
    for i in sides:
        pane(i*5.6, k*6.1, 1.4, 1.6, 2.6, 0 if k > 0 else 180, seal)
box(7.6, 0, 13.5, 3.2, 4, 2, steel)
bar((9.6, 3, 12.4), (9.6, 3, 16), .1, rim)
out('flats', 'Terraced harbour flats with storm balconies')

# A keeper's house.
tier(0, 0, -1, 4.6, 11.6, 9.6, 11, 9, ivory)
extrude([(-6.3, 4.5), (6.3, 4.5), (6.3, 5.2), (3.6, 7.8), (-3.6, 7.8), (-6.3, 5.2)], 'y', 0, 10.2, blue)
box(0, 0, 7.9, 6, 6.6, .4, rim)
tier(0, 0, -1, .5, 12, 10, 11.8, 9.8, grit)
for k in sides:
    for i in sides:
        box(i*3.4, k*4.8, 2.7, 2.7, .3, 2, seal)
        pane(i*3.4, k*4.97, 2.7, 2.2, 1.5, 0 if k > 0 else 180, glow)
        box(i*5.9, k*4.8, 2.2, .9, .9, 5.4, steel)
    box(0, k*4.9, 1.5, 1.9, .4, 3, steel)
    pane(0, k*5.12, 1.5, 1.4, 2.6, 0 if k > 0 else 180, blue)
    box(0, k*5.3, 3.3, 2.6, 1.4, .2, brass)
lathe(3.6, -2, [(.55, 7.6), (.55, 9.4)], steel, 8, False)
lathe(3.6, -2, [(.8, 9.4), (.8, 9.8)], ink, 8, False)
out('house', "Keeper's house with chamfered storm roof")

# Lighthouse.
lathe(0, 0, [(6.4, -1.5), (6, 1.4)], grit, 16, False)
lathe(0, 0, [(4.7, 1.4), (4.05, 11)], ivory, 16)
lathe(0, 0, [(4.05, 11), (3.6, 17.5)], blue, 16)
lathe(0, 0, [(3.6, 17.5), (2.95, 27)], ivory, 16)
lathe(0, 0, [(3, 26.6), (4.7, 28), (4.7, 28.6)], steel, 16, False)
hoop(0, 0, 29.5, 4.5, .12, .12, brass, 16, flat=True)
for i in range(8):
    a = math.tau*i/8
    pole(4.5*math.cos(a), 4.5*math.sin(a), 28.6, .95, .06, brass, 4)
    pole(2.55*math.cos(a), 2.55*math.sin(a), 28.6, 4.4, .1, ink, 4)
lathe(0, 0, [(2, 28.6), (2, 32.8)], glow, 12, False)
lathe(0, 0, [(3.1, 32.8), (2.7, 34), (.4, 36.4), (.12, 39)], blue, 16, False)
for j in range(4):
    pane(0, 4.85-.33*j, 5+6*j, .9, 1.7, 0, glow)
box(0, 5, 2.6, 2.2, 2, 3.4, steel)
pane(0, 6.05, 2.5, 1.5, 2.8, 0, blue)
out('light', 'Harbour light')

# Lifeboat hall.
extrude([(-15, -1.2), (15, -1.2), (15, 7.5), (10.5, 12.4), (-10.5, 12.4), (-15, 7.5)], 'y', 0, 21, ivory)
extrude([(-15.5, 7.2), (-15.5, 8), (-10.8, 13.1), (10.8, 13.1), (15.5, 8), (15.5, 7.2), (10.4, 12.2), (-10.4, 12.2)], 'y', 0, 22.6, blue)
for k in sides:
    for i in sides:
        box(i*6.6, k*10.5, 4.2, 10.8, .8, 8.6, steel)
        for j in range(7):
            box(i*6.6, k*10.95, 1+j*1.1, 9.6, .3, .8, rim if j % 3 else brass)
        box(i*13.4, k*10.6, 3.6, 1.6, 1.6, 9.4, grit)
    box(0, k*10.7, 4.2, 1.6, 1.4, 9.4, grit)
    arch(0, k*10.72, 10.4, .95, k < 0)
    for i in sides:
        box(i*6.6, k*11, 8.9, 8, .5, .4, glow)
for s in sides:
    for i in range(5):
        pane(s*15.06, (i-2)*4, 5, 2.6, 1.6, 90*s, glow if i % 2 else glass)
box(0, 0, 13.6, 5, 14, 1.2, steel)
for i in range(4):
    lathe(0, (i-1.5)*3.4, [(1.1, 14.2), (1.1, 14.8)], ink, 10, False)
out('hall', 'Lifeboat hall behind storm shutters')

# Sea wall, sixteen metres of it.
extrude([(-3.4, -3), (2.6, -3), (1.5, 4.2), (-1.5, 4.2)], 'x', 0, 16, grit)
extrude([(-1.9, 4), (1.9, 4), (1.9, 4.7), (-1.9, 4.7)], 'x', 0, 16.1, ivory)
box(0, 1.75, 5.2, 16.1, .5, 1.1, ivory)
for x in (-8, 0):
    extrude([(-4.8, -3), (2.9, -3), (1.9, 5), (-2, 5)], 'x', x, 1.7, ivory)
    box(x, 0, 5.2, 1.9, 4.2, .4, blue)
for i in (-4, 4):
    box(i, 1.72, 3.2, 1.7, .3, .7, ink)
    box(i, 1.86, 3.2, 1.3, .12, .4, glow)
rail(-7, -1, -1.7, 4.7)
rail(1, 7, -1.7, 4.7)
out('wall', 'Sea wall with buttresses and step lights')

# Dockside crane.
for i in sides:
    for k in sides:
        bar((i*4, k*3.6, 0), (i*2.2, k*2, 13), .42, blue, 6)
        box(i*4, k*3.6, .5, 1.6, 2.2, 1.3, steel)
    bar((i*4, -3.6, .8), (i*3, 2.8, 7), .2, blue, 4)
    bar((i*3, -2.8, 7), (i*2.2, 2, 13), .2, blue, 4)
box(0, 0, 13.4, 6, 5.6, 1.2, steel)
box(0, -1.4, 16, 4.4, 5.4, 4.2, ivory, .3)
pane(0, 1.35, 16.3, 3.2, 1.8, 0, glass)
box(0, -5.4, 15.6, 3.6, 2.8, 3, grit)
for i in sides:
    bar((i*1.2, 1, 16.5), (i*.4, 22, 25), .24, brass, 5)
bar((0, 0, 19), (0, 22, 26.2), .24, brass, 5)
for j in range(6):
    y = 3+j*3.3
    bar((1.1-j*.12, y, 17.3+j*1.33), (0, y+1.6, 20+j*1.2), .1, brass, 4)
    bar((-1.1+j*.12, y, 17.3+j*1.33), (0, y+1.6, 20+j*1.2), .1, brass, 4)
bar((0, -1.6, 18), (0, -2.4, 24), .25, blue)
bar((0, -2.4, 24), (0, 22, 26), .07, ink, 4)
bar((0, 21.6, 25.4), (0, 21.6, 9), .06, ink, 4)
box(0, 21.6, 8.4, .9, .9, 1.4, safety)
box(0, 21.6, 5.2, 2.6, 6, 2.6, blue)
box(0, 22, 26.4, .5, .5, .5, glow)
out('crane', 'Dockside crane with a container on the hook')

# Street, twelve metres square, and a square with the mark.
plate([(-6, -6), (6, -6), (6, 6), (-6, 6)], .05, tarmac)
for s in sides:
    strip((s*5.3, -6), (s*5.3, 6), 1.3, .09, sand)
    strip((s*4.4, -6), (s*4.4, 6), .16, .08, white)
strip((0, -6), (0, 6), .2, .08, brass, 2, 2)
settle()
out('street', 'Harbour road')

plate([(-6, -6), (6, -6), (6, 6), (-6, 6)], .05, sand)
for i in range(-1, 3):
    strip((-6, i*4-2), (6, i*4-2), .1, .07, grit)
    strip((i*4-2, -6), (i*4-2, 6), .1, .07, grit)
settle()
out('paving', 'Granite paving')

lathe(0, 0, [(.55, -.4), (.45, .5)], grit, 8, False)
pole(0, 0, .4, 5.4, .14, steel, 6)
for s in sides:
    bar((0, 0, 5.4), (s*1.1, 0, 5.9), .09, steel, 4)
    box(s*1.2, 0, 5.8, .7, .5, .5, ink)
    box(s*1.2, 0, 5.52, .5, .36, .14, glow)
    box(s*.62, 0, 3.9, .95, .06, 2, blue)
    box(s*.62, 0, 4.4, .55, .1, .13, white)
box(0, 0, 5.9, .4, .4, .3, brass)
out('lamp', 'Twin street lamp with Compact banners')

pad(white, tarmac, blue, glow)
for k in sides:
    strip((-2.6*k, -4), (-2.6*k, 2.4), 1.3, .08, white)
strip((-5, 4), (5, 4), 2, .08, white)
out('pad', 'Harbour landing pad')

# Memorial: a rescue bell under its own small arch.
tier(0, 0, -.8, .7, 9, 9, 8.4, 8.4, grit)
tier(0, 0, .7, 1.4, 6, 6, 5.6, 5.6, ivory)
for s in sides:
    tier(s*1.9, 0, 1.4, 6.6, 1.5, 1.9, 1.1, 1.5, ivory)
box(0, 0, 7.1, 6.4, 2.2, 1, blue)
lathe(0, 0, [(1.05, 3.4), (.8, 4), (.62, 5.4), (.2, 6), (.1, 6.6)], brass, 12)
for i in range(4):
    a = math.tau*(i+.5)/4
    box(3.7*math.cos(a), 3.7*math.sin(a), 1, .7, .7, .9, glow)
out('bell', 'Rescue bell memorial')

# Tide Gate Station. A floodgate in orbit: two pylons, a lintel, twin beacons.
def station(links=False):
    berth(ivory, steel, mint, brass, links)
    for s in sides:
        x = s*50
        tier(x, -3, 7, 60, 26, 42, 17, 26, ivory)
        tier(x, -3, -44, 7, 15, 24, 26, 42, ivory)
        tier(x, -3, 13, 19, 25.6, 41.4, 24.7, 39.6, blue)
        tier(x, -3, -5, 1, 23.8, 38.4, 25.3, 41, steel)
        tier(x, -3, -50, -44, 9, 14, 16, 25, steel)
        box(x, -3, -51, 6, 9, 2.4, glow)
        box(x, -3, 61, 20, 29, 2.4, blue)
        beacon(x, -3, 62, 3)
        for k in sides:
            for j in range(7):
                pane(x, -3+k*(17.6-1.02*j), 24+j*5, 11-.5*j, 1.5, 0 if k > 0 else 180, glow if (j+k) % 3 else glass)
            box(x, -3+k*19.4, 2, 5, 5, 60, steel)
            box(x, -3+k*21.8, 2, 1.6, .6, 52, glow)
        for j in range(9):
            pane(x+s*(12.6-.6*j), -3, 11+j*5, 18-.9*j, 1.5, 90*s, glow if j % 3 else glass)
        # Berths for rescue cutters, hung out on arms.
        for z in (4, 28):
            box(s*70, -3, z, 22, 5, 3.4, steel)
            box(s*82, -3, z, 5, 26, 6, ivory, .8)
            box(s*82, -3, z, 5.4, 20, 2, blue)
            box(s*84.7, -3, z, .4, 14, 1, glow)
            for k in sides:
                box(s*82, -3+k*13.6, z, 3, 1.6, 3.6, brass)
    box(0, -3, 47, 84, 27, 14, ivory, 1.4)
    box(0, -3, 55, 88, 29, 3, blue)
    box(0, -3, 39.4, 80, 20, 1.6, ink)
    for i in range(7):
        box((i-3)*10.6, -3, 38.4, 5, 15, .8, glow)
    for k in sides:
        for i in range(16):
            pane((i-7.5)*4.8, -3+k*13.56, 43.6, 3.4, 2, 0 if k > 0 else 180, glow if i % 4 else glass)
        arch(0, -3+k*13.7, 49.4, 3.4, k < 0)
    for i in range(11):
        box(0, -13, 20.4+i*1.75, 72, 1.6, 1.4, rim if i % 2 else steel)
    box(0, -13, 19.6, 72, 2.4, 1, brass)
    tier(0, -3, 56, 66, 30, 18, 24, 13, ivory)
    windows(0, -3, 58, 65, 27, 15.6, 9, 2, glow, glass, (2.1, 1.7), 3)
    box(0, -3, 66.6, 25, 14, 1.4, blue)
    hoop(0, -3, 74, 7, .8, 1.2, rim, 24)
    pole(0, -3, 67, 18, .5, steel, 6)
    box(0, -3, 85.5, 1.2, 1.2, 1.2, glow)
    for i, (w, d, z0, z1, c) in enumerate([(44, 36, -16, -6, ivory), (32, 26, -27, -16, steel), (20, 17, -36, -27, ivory)]):
        tier(0, -3, z0, z1, w-6, d-5, w, d, c)
        box(0, -3, z1-.6, w+.8, d+.8, 1.2, blue)
        windows(0, -3, z0+3, z1-2.4, w-2.4, d-2, 9-2*i, 1, glow, glass, (2.2, 1.7), 3)
    box(0, -3, -37, 9, 8, 2, glow)


station()
out('station', 'Orbital floodgate: twin pylons, lintel and beacons round the hangar')
station(True)
out('home', 'Orbital floodgate of the home world: as the station, with two ways through the rear to its public hall')

finish_kit()
