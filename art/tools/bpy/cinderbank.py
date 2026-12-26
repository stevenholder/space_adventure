"""Cinderbank's capital and its station: the Kiln League's foundry city.
Blender 4.5 -b --python art/tools/bpy/cinderbank.py
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from station_kit import (box, tube, shaft, finish, finish_kit, plate, strip, circle, settle,
                         rim, steel, ink, brass, warm)
from city_kit import (bar, pole, extrude, tier, lathe, hoop, pane, windows, pad, berth, save, sides)

red = finish('Vermilion enamel', 'bc442b', .42, .25)
rust = finish('Burnt iron', '67291f', .64, .35)
sand = finish('Sandstone enamel', 'd3c4a7', .53, .12)
stone = finish('Ferric sandstone', 'a05e3e', .9)
glass = finish('Smoked blue', '254354', .16, .44)
canvas = finish('Saffron canvas', 'e9ae50', .79)
coal = finish('Coal', '272630', .92)
hot = finish('Molten charge', 'ff7711', .3, light=4)
amber = finish('Pilot lamp', 'ffa23e', .37, light=1.8)
slab = finish('Pad concrete', '8d8479', .8)
bone = finish('Stencil bone', 'e3d5b8', .62)


def out(key, text): save('cinderbank', key, text)


def slashes(x, y, z, s, turn=0, c=bone):
    """The League's mark: twin rising slashes."""
    for i in sides:
        a = i*.55*s
        d = -1 if turn == 180 else 1
        extrude([(x+(a-.62*s)*d, z-s), (x+(a-.12*s)*d, z-s), (x+(a+.62*s)*d, z+s), (x+(a+.12*s)*d, z+s)], 'y', y, .12, c)


def truss(a, b, y, depth, r, n, c=red):
    """A flat braced girder from a to b in the XZ plane."""
    (ax, az), (bx, bz) = a, b
    length = math.hypot(bx-ax, bz-az)
    ux, uz = -(bz-az)/length*depth, (bx-ax)/length*depth
    bar((ax, y, az), (bx, y, bz), r, c, 4)
    bar((ax+ux, y, az+uz), (bx+ux, y, bz+uz), r, c, 4)
    for i in range(n):
        s, t = i/n, (i+1)/n
        p = (ax+(bx-ax)*s, y, az+(bz-az)*s)
        q = (ax+ux+(bx-ax)*t, y, az+uz+(bz-az)*t)
        if i % 2:
            p, q = (p[0]+ux, y, p[2]+uz), (q[0]-ux, y, q[2]-uz)
        bar(p, q, r*.6, c, 4)


def saw(w, d, z, teeth, c, up=3.4, face=glass):
    """A sawtooth roof, glazed on the steep side."""
    t = w/teeth
    for i in range(teeth):
        x = -w/2+i*t
        extrude([(x, z), (x+t, z), (x+.5, z+up)], 'y', 0, d, c)
        extrude([(x-.12, z+.5), (x+.1, z+.5), (x+.52, z+up-.4), (x+.34, z+up-.4)], 'y', 0, d*.88, face)


# The works council: an A of red trusses over an open furnace hall.
for s in sides:
    extrude([(s*14, -1.5), (s*27, -1.5), (s*21, 13), (s*14, 13)], 'y', 0, 24, sand)
    extrude([(s*27.4, -1.5), (s*28.2, -1.5), (s*22, 13.5), (s*21, 13.5)], 'y', 0, 17, red)
    for k in sides:
        y = k*11
        truss((s*25, 0), (s*2.4, 43), y, s*-3.4, .55, 7)
        box(s*25.5, y, .8, 5, 4.6, 3, steel)
        for j in range(2):
            pane(s*(18.6-.6*j), k*12.06, 4+4.6*j, 6, 2, 0 if k > 0 else 180, amber if j else glass)
    for z, x in ((14.6, 17.4), (28.6, 10)):
        bar((s*x, -11, z), (s*x, 11, z), .45, red, 4)
box(0, 0, 13.6, 42, 23, 1.6, steel)
box(0, 0, 21.4, 21.5, 19, 1.2, steel)
tier(0, 0, 14.4, 21, 30, 19, 23, 19, sand)
tier(0, 0, 22, 28.6, 19, 17, 12, 17, sand)
windows(0, 0, 15.4, 20.6, 24, 18.95, 8, 1, amber, glass, (2.2, 2.6), 3, (0, 180))
windows(0, 0, 23, 28, 13, 16.95, 5, 1, amber, glass, (1.9, 2.4), 2, (0, 180))
for k in sides:
    slashes(0, k*11.6, 34.4, 3.6, 0 if k > 0 else 180)
    box(0, k*11.3, 34.2, 9.6, .4, 9.2, rust)
    box(0, k*11, 13.7, 28, 2, 1.8, red)
lathe(0, -1, [(4.8, 0), (4.8, 1.6), (3.2, 5.4), (2, 10), (2, 13)], coal, 12, False)
lathe(0, -1, [(4.9, 1.7), (4.2, 3.4)], hot, 12, False)
lathe(0, -1, [(2.6, 28), (2.2, 40), (1.9, 52)], rust, 12)
for z in (33, 43, 51):
    lathe(0, -1, [(2.9, z), (2.9, z+.8)], red, 12, False)
lathe(0, -1, [(1.6, 51.9), (1.6, 52.3)], hot, 10, False)
out('council', 'Works council: a truss frame over the first furnace')

# Gantry tower: cabins hung in a braced frame.
for s in sides:
    for k in sides:
        tier(s*8, k*6, -1.5, 47, 1.7, 1.7, 1.5, 1.5, red)
        box(s*8, k*6, .2, 3.4, 3.4, 2.6, slab)
for j in range(4):
    z = 1+11.4*j
    for k in sides:
        a = 1 if j % 2 else -1
        bar((-8*a, k*6.4, z), (8*a, k*6.4, z+11.4), .36, red, 4)
        bar((k*8.4, -6*a, z), (k*8.4, 6*a, z+11.4), .36, red, 4)
    if j:
        o = 1.1 if j % 2 else -.8
        box(0, o, z+4.4, 14.4, 11.6, 7.8, sand if j % 2 else rust)
        windows(0, o, z+1.6, z+7.6, 14.4, 11.6, 5, 2, amber, glass, (1.7, 1.6), 3)
    box(0, 0, z, 17.6, 13.6, .8, steel)
box(0, 0, 3.4, 10, 8, 6, slab)
box(0, 4.4, 2.6, 4.4, 1.2, 4.4, red)
pane(0, 5.05, 2.4, 3.2, 3.6, 0, amber)
box(0, 0, 47.2, 18, 14, 1, steel)
extrude([(-8.6, 47.7), (8.6, 47.7), (-7.6, 53)], 'y', 0, 12, red)
bar((4, 0, 48), (13.5, 0, 55), .4, brass, 4)
bar((13.3, 0, 55), (13.3, 0, 45), .07, ink, 4)
box(13.3, 0, 44.4, 1, 1, 1.4, brass)
box(-7.5, 0, 53.6, .8, .8, .8, hot)
out('tower', 'Gantry tower with cabins hung in a red frame')

# Row housing, sawtooth roofs.
tier(0, 0, -1.2, 8.4, 24, 11, 23, 10.4, stone)
tier(0, 0, -1.2, .9, 24.6, 11.6, 24.4, 11.4, slab)
saw(23.4, 11, 8.4, 4, sand, 3.8)
for k in sides:
    for i in range(4):
        x = (i-1.5)*5.8
        box(x-2.9, k*5.4, 4, .7, 1.2, 9.4, red)
        box(x-.9, k*5.45, 1.5, 1.7, .4, 3.1, steel)
        pane(x-.9, k*5.7, 1.45, 1.2, 2.6, 0 if k > 0 else 180, rust)
        pane(x+1.2, k*5.68, 2.2, 1.7, 1.4, 0 if k > 0 else 180, amber if (i+k) % 3 else glass)
        for j in sides:
            pane(x+j*1.3, k*5.5, 6, 1.5, 1.5, 0 if k > 0 else 180, amber if (i+j+k) % 2 else glass)
        box(x-.1, k*6, 3.7, 4.6, 1.5, .18, canvas if i % 2 else red, tilt=k*-14)
    box(11.6, k*5.4, 4, .7, 1.2, 9.4, red)
for x in (-6, 6):
    lathe(x, -3, [(.6, 8), (.5, 14)], rust, 8, False)
out('row', 'Foundry row housing under a sawtooth roof')

# Workshop.
tier(0, 0, -1.2, 7.4, 18, 14, 17.4, 13.4, sand)
tier(0, 0, -1.2, 1.4, 18.5, 14.5, 18.3, 14.3, rust)
saw(18, 14, 7.4, 3, red, 3.6)
box(0, 6.8, 3.2, 8.6, 1, 6.6, steel)
for j in range(6):
    box(0, 7.36, .7+j, 7.6, .16, .76, rim if j % 2 else rust)
for s in sides:
    bar((s*8.8, 7, 0), (s*5, 7, 7.6), .3, red, 4)
    pane(s*8.95, 0, 4.6, 7, 1.8, 90*s, amber)
box(0, 7.5, 6.7, 7, .4, .4, amber)
slashes(0, -6.95, 4.6, 1.5, 180, rust)
pole(6.8, -4, 7, 9, .55, rust, 8)
out('shop', 'Sawtooth workshop')

# Foundry: a long hall with two casting bays and a crane rail.
extrude([(-17, -1.2), (17, -1.2), (14.6, 11), (-14.6, 11)], 'y', 0, 26, stone)
box(0, 0, 11.4, 31, 27, 1, steel)
saw(29, 26, 11.8, 4, red, 5)
for k in sides:
    for i in sides:
        box(i*7.2, k*12.9, 4.4, 9.4, 1, 9.2, steel)
        pane(i*7.2, k*13.44, 4, 7.6, 7.6, 0 if k > 0 else 180, coal)
        pane(i*7.2, k*13.5, 1.6, 6.4, 2.6, 0 if k > 0 else 180, hot)
        box(i*7.2, k*13.6, 8.8, 8, .5, .5, amber)
    truss((-16, 9), (16, 9), k*14, 2, .3, 8)
for s in sides:
    for i in range(4):
        box(s*16, (i-1.5)*6.8, 4.4, 1.4, 1.4, 12, red, roll=s*-11)
        pane(s*16.1, (i-1.5)*6.8+3.4*(i < 3), 6.4, 2.6, 1.8, 90*s, amber, 11)
out('foundry', 'Casting hall with open hearths')

# Furnace stack.
lathe(0, 0, [(7, -1.5), (6.4, 4)], slab, 12, False)
lathe(0, 0, [(5, 4), (5.6, 8), (3.4, 15), (2.7, 34)], rust, 14)
lathe(0, 0, [(5.4, 5), (5.75, 7)], hot, 14, False)
for z, r in ((10.6, 4.95), (16, 3.6), (23, 3.3), (31, 3.05)):
    lathe(0, 0, [(r+.3, z), (r+.3, z+.8)], red, 14, False)
lathe(0, 0, [(2.3, 34), (2.3, 34.5)], hot, 12, False)
for i in range(4):
    a = math.tau*(i+.5)/4
    bar((7.4*math.cos(a), 7.4*math.sin(a), 0), (3.2*math.cos(a), 3.2*math.sin(a), 19), .32, red, 4)
tube([(4.6, 0, 9), (9, 0, 10), (9, 0, 0)], .9, steel, 8)
hoop(0, 0, 20.6, 4.6, 1.5, .2, steel, 14, flat=True)
hoop(0, 0, 21.6, 5.2, .1, .1, brass, 14, flat=True)
out('stack', 'Blast furnace and stack')

# Rampart, sixteen metres.
extrude([(-4, -3), (3.4, -3), (1.2, 6), (-1.6, 6)], 'x', 0, 16, stone)
box(0, -.2, 6.3, 16.1, 3.6, .7, sand)
for x in (-8, 0):
    extrude([(-5, -3), (4.6, -3), (1.6, 7.4), (-2, 7.4)], 'x', x, 1.3, red)
for x in (-4, 4):
    slashes(x, 2.52, 2.6, 1.3)
    box(x, 1.5, 7, 6.6, .12, .12, brass)
    for i in (-3, 0, 3):
        box(x+i, 1.5, 6.8, .1, .1, .9, brass)
box(0, 1.9, 6.9, .8, .6, .6, amber)
out('rampart', 'Leaning rampart with red ribs')

# Ore bridge, twenty-four metres: it carries a belt over the streets.
for k in sides:
    truss((-12, 9), (12, 9), k*1.8, 2.8, .2, 8)
box(0, 0, 9, 24, 3.4, .3, steel)
box(0, 0, 9.6, 24, 2.2, .3, coal)
for i in range(9):
    lathe((i-4)*2.7, (i % 3-1)*.3, [(.95, 9.7), (.5, 10.3), (0, 10.6)], rust, 6, False)
extrude([(-2.2, 12), (2.2, 12), (0, 13.2)], 'x', 0, 24, sand)
for k in sides:
    bar((-9, k*4.2, -.6), (-9, k*1.4, 9), .36, red, 4)
    box(-9, k*4.2, .2, 1.8, 1.8, 1.6, slab)
bar((-9, -3, 4), (-9, 3, 4), .22, red, 4)
box(0, 0, 8.6, 1.2, .8, .4, amber)
out('belt', 'Ore belt on a braced bridge')

# Road and yard.
plate([(-6, -6), (6, -6), (6, 6), (-6, 6)], .05, slab)
for s in sides:
    strip((s*5.5, -6), (s*5.5, 6), .9, .08, rust)
    strip((s*4.2, -6), (s*4.2, 6), .18, .08, brass)
strip((0, -6), (0, 6), .7, .08, coal, 1.1, .4)
settle()
out('street', 'Haul road')

plate([(-6, -6), (6, -6), (6, 6), (-6, 6)], .05, stone)
for i in range(-1, 3):
    strip((-6, i*4-2), (6, i*4-2), .16, .07, rust)
    strip((i*4-2, -6), (i*4-2, 6), .16, .07, rust)
settle()
out('paving', 'Yard paving')

box(0, 0, 0, 1.1, 1.1, 1.2, slab)
bar((-.5, 0, .3), (.5, 0, 6.4), .15, red, 4)
bar((.6, 0, .4), (.35, 0, 5.4), .1, red, 4)
bar((.4, 0, 6.3), (2, 0, 6.7), .11, red, 4)
box(1.9, 0, 6.4, 1.1, .6, .4, ink)
box(1.9, 0, 6.17, .9, .44, .12, amber)
box(-.75, 0, 4.3, 1.1, .06, 1.9, red)
slashes(-.75, 0, 4.4, .55)
out('lamp', 'Yard lamp with League banner')

pad(bone, slab, red, amber)
for i in sides:
    a = i*2.4
    plate([(a-3, -4.6), (a-.6, -4.6), (a+3, 4.6), (a+.6, 4.6)], .08, bone)
out('pad', 'Haulage landing pad')

# Monument: the first ladle, tipping.
tier(0, 0, -.8, 1, 9, 9, 8, 8, slab)
for s in sides:
    extrude([(s*3.6-1, 1), (s*3.6+1, 1), (s*3+.5, 7), (s*3-.5, 7)], 'y', 0, 1.6, red)
shaft(0, 0, 6.2, .35, .1, steel)
bar((-3.2, 0, 6.2), (3.2, 0, 6.2), .3, steel, 8)
lathe(0, 0, [(1.3, 3.6), (1.9, 4.2), (2.3, 7.4), (2.4, 7.5)], coal, 12, False)
lathe(0, 0, [(2.1, 7.5), (2.1, 7.6)], hot, 12, False)
box(0, 2.6, 1.6, 4.4, 1.8, 1.1, stone)
slashes(0, 3.55, 1.7, .4)
out('ladle', 'The first ladle, a monument')

# Slagline Station: a braced triangle round the hangar, a furnace for a keel.
def station(links=False):
    berth(sand, steel, amber, red, links)
    for y in (23.5, -33):
        for s in sides:
            truss((s*74, -24), (s*2, 78), y, s*-10, 1.7, 9)
            box(s*70, y, -22, 16, 9, 12, sand, 1)
            box(s*70, y, -22, 16.6, 6, 3, red)
        truss((-66, -30), (66, -30), y, 9, 1.5, 12)
        box(0, y, 71, 12, 7, 12, red, 1)
        box(0, y, 79, 5, 5, 5, hot, .5)
    for s in sides:
        for x, z in ((66, -14), (48.5, 12), (31, 36), (14, 60)):
            bar((s*x, -33, z), (s*x, 23.5, z), 1.1, red, 4)
        for a, b in (((66, -14), (48.5, 12)), ((48.5, 12), (31, 36))):
            bar((s*a[0], -33, a[1]), (s*b[0], 23.5, b[1]), .7, red, 4)
        # Freight arms with boxes for the ore run.
        box(s*62, -5, 5, 46, 6, 5, steel)
        truss((s*42, 8), (s*104, 8), -5, 5, .8, 8)
        for i in range(4):
            x = s*(63+i*13)
            box(x, -5, -4.4, 10, 22, 9, (rust, sand, red, canvas)[i], .4)
            box(x, -5, -4.4, 10.4, 3, 9.4, ink)
            box(x, -5, 1.4, 3, 4, 4, brass)
        box(s*108, -5, 6, 7, 16, 14, red, 1)
        box(s*111.8, -5, 6, .5, 11, 2, hot)
        pane(s*40.1, 0, 14, 30, 3, 90*s, amber)
        tier(s*20, -26, 19, 33, 14, 14, 11, 11, sand)
        windows(s*20, -26, 21, 32, 12.4, 12.4, 5, 3, amber, glass, (1.6, 1.8), 3)
        lathe(s*20, -26, [(3, 33), (2.6, 54)], rust, 10)
        lathe(s*20, -26, [(2.2, 54), (2.2, 54.6)], hot, 10, False)
    extrude([(-29, 19), (-9, 19), (-27, 29)], 'y', 8, 26, red)
    extrude([(-9, 19), (10, 19), (-7, 29)], 'y', 8, 26, sand)
    extrude([(10, 19), (30, 19), (12, 29)], 'y', 8, 26, red)
    for x in (-28.4, -8.4, 10.6):
        extrude([(x-.4, 20.5), (x, 20.5), (x+1.7, 28), (x+1.3, 28)], 'y', 8, 23, amber)
    slashes(0, 25.2, 38, 7)
    slashes(0, -34.4, 38, 7, 180)
    box(0, 24.2, 38, 25, 1, 18, rust)
    box(0, -33.6, 38, 25, 1, 18, rust)
    lathe(0, -4, [(23, -9), (23, -6)], steel, 16, False)
    lathe(0, -4, [(3.4, -54), (8, -48), (11, -34), (17, -20), (19, -9)], coal, 16)
    for z, r in ((-46, 9.2), (-32, 12.4), (-18, 18.3)):
        lathe(0, -4, [(r, z), (r+.6, z+2.4)], red, 16, False)
    lathe(0, -4, [(11.4, -36), (13.2, -29.6)], hot, 16, False)
    lathe(0, -4, [(2.6, -55), (3, -54)], hot, 12, False)
    for i in range(6):
        a = math.tau*i/6
        bar((21*math.cos(a), -4+21*math.sin(a), -9), (8*math.cos(a), -4+8*math.sin(a), -49), .7, red, 4)


station()
out('station', 'Orbital foundry: a braced frame round the hangar over a furnace keel')

station(True)
out('home', 'Orbital foundry of the home world: as the station, with two ways through the rear to its public hall')

finish_kit()
