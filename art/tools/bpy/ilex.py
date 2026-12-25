"""Ilex's capital and its station: the Canopy Assembly's garden city.
Blender 4.5 -b --python art/tools/bpy/ilex.py
"""
import math
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from station_kit import (box, tube, shaft, finish, finish_kit, plate, strip, circle, settle, shape,
                         rim, steel, brass, greens, mint)
from city_kit import (bar, pole, tier, lathe, hoop, pane, windows, pad, berth, save, sides)

jade = finish('Assembly jade', '17664f', .39, .27)
patina = finish('Oxidized teal', '398779', .63, .21)
bronze = finish('Antique bronze', '886043', .37, .54)
shell = finish('Shell limestone', 'fff3d8', .46, .13)
oak = finish('Oiled decking', 'd39b69', .63)
glass = finish('Botanical glazing', '81c7bb', .14)
dusk = finish('Solar glass', '244560', .17, .44)
soil = finish('Compost', '483328', .96)
bark = finish('Umbrella bark', '614539', .86)
pink = finish('Fire orchid', 'ff6745', .6)
lamp = finish('Honey lamp', 'ffb856', .3, light=2.7)
rng = random.Random(7)


def out(key, text): save('ilex', key, text)


def disc(x, y, z, r, up, c, under, n=24):
    """A canopy: thin at its edge, thicker in the middle."""
    lathe(x, y, [(r*.35, z-up*.7), (r*.97, z-.1), (r, z+.25)], under, n)
    lathe(x, y, [(r, z+.2), (r*.72, z+up*.5), (r*.3, z+up*.85), (0, z+up)], c, n)


def leaves(x, y, z, r, up, c, n=9):
    """One lump of foliage."""
    lathe(x, y, [(r*.45, z-up*.35), (r, z), (r*.78, z+up*.5), (0, z+up)], c, n, turn=rng.random())


def bush(x, y, z, r):
    leaves(x, y, z, r, r*.9, greens[rng.randrange(5)], 6)


def moon(x, y, z, s, turn=0, c=shell):
    """The Assembly's mark: a ring and a dot."""
    if turn == 'flat':
        circle(x, y, 1.6*s, .4*s, z, c, 24)
        plate([(x+.55*s*math.cos(math.tau*i/12), y+.55*s*math.sin(math.tau*i/12)) for i in range(12)], z, c)
        return
    hoop(x, y, z, 1.6*s, .4*s, .12, c, 16)
    hoop(x, y, z, .28*s, .56*s, .12, c, 8)


# The ring capitol.
lathe(0, 0, [(24, -1.5), (24, .5), (23, .5), (23, 1)], shell, 28, False)
for i in range(14):
    a = math.tau*(i+.5)/14
    x, y = math.cos(a), math.sin(a)
    if abs(x) < .3:
        continue
    tube([(20*x, 20*y, 1), (19*x, 19*y, 6), (16*x, 16*y, 9.4)], .55, shell, 5)
lathe(0, 0, [(13, 1), (13, 9)], glass, 20, False)
for j in (1, 4.6, 8.4):
    lathe(0, 0, [(13.25, j), (13.25, j+.5)], jade, 20, False)
lathe(0, 0, [(13, 9), (25, 10.4), (25.4, 11.2)], bronze, 28)
lathe(0, 0, [(25.4, 11.1), (20, 12.6), (12.6, 13.4)], shell, 28)
lathe(0, 0, [(12.6, 13.2), (12.2, 17)], lamp, 20, False)
lathe(0, 0, [(12.9, 17), (13.3, 17.6), (11.4, 22), (7, 25.4), (3, 26.6)], jade, 20)
for i in range(10):
    a = math.tau*i/10
    x, y = math.cos(a), math.sin(a)
    tube([(13.4*x, 13.4*y, 17.4), (11.6*x, 11.6*y, 22), (7.1*x, 7.1*y, 25.6), (3*x, 3*y, 26.8)], .2, shell, 4)
lathe(0, 0, [(3, 26.4), (2.2, 28), (1.2, 40), (.2, 47)], shell, 10)
hoop(0, 0, 36, 15, 1.1, 1, shell, 32, flat=True)
hoop(0, 0, 36.6, 15, .4, .2, jade, 32, flat=True)
for i in range(4):
    a = math.tau*(i+.5)/4
    bar((1.4*math.cos(a), 1.4*math.sin(a), 38), (14.6*math.cos(a), 14.6*math.sin(a), 36.2), .16, bronze, 4)
for k in sides:
    hoop(0, k*21.5, .8, 5.4, 1.4, 2.6, shell, 12, 0, 180)
    hoop(0, k*21.5, .8, 4.6, .3, 2.8, lamp, 12, 8, 172)
    moon(0, k*24.6, 9, .001)
for i in range(6):
    a = math.tau*(i+.5)/6
    bush(21.6*math.cos(a), 21.6*math.sin(a), 12.6, 1.7)
out('capitol', 'Ring capitol of the Assembly under its survey ring')

# Canopy tower.
lathe(0, 0, [(7.6, -1.5), (7, .6), (4.6, 3), (3.6, 8), (3.4, 40)], shell, 14)
for j, (z, r) in enumerate(((11, 9.6), (20, 12), (29, 10), (39, 13.6))):
    lathe(0, 0, [(3.6, z-2.2), (r-1, z)], bronze, 18)
    lathe(0, 0, [(r-1, z), (r-1, z+3)], lamp if j % 2 else dusk, 18, False)
    disc(0, 0, z+3.2, r+1, 1.6, jade if j % 2 else shell, bronze, 18)
    for i in range(3):
        a = math.tau*(i/3+j*.13)
        bush((r-1.6)*math.cos(a), (r-1.6)*math.sin(a), z+4, 1.4)
lathe(0, 0, [(1.4, 44), (.8, 50), (.15, 58)], shell, 8)
hoop(0, 0, 51, 5, .5, .5, jade, 18, flat=True)
for i in range(3):
    a = math.tau*i/3
    bar((0, 0, 52), (5*math.cos(a), 5*math.sin(a), 51), .1, bronze, 4)
hoop(0, 6.4, .4, 2.6, .8, 1.8, shell, 10, 0, 180)
pane(0, 6, 1.7, 3.2, 3, 0, lamp)
out('tower', 'Canopy tower with four garden decks')

# Pod house on short legs.
for i in range(5):
    a = math.tau*(i+.5)/5
    bar((4.6*math.cos(a), 4.6*math.sin(a), -.8), (3.4*math.cos(a), 3.4*math.sin(a), 1.6), .3, bronze, 5)
lathe(0, 0, [(3, .9), (5.4, 1.6), (6, 3)], shell, 18)
lathe(0, 0, [(5.85, 3), (5.7, 4.9)], lamp, 18, False)
for i in range(9):
    a = math.tau*i/9
    pole(5.85*math.cos(a), 5.85*math.sin(a), 2.8, 2.2, .14, shell, 4)
lathe(0, 0, [(6.9, 4.8), (7, 5.2), (5.6, 6.9), (2.6, 8.1), (0, 8.4)], jade, 18)
lathe(0, 0, [(1.4, 8), (1.4, 8.9), (0, 9.4)], glass, 10)
box(0, 6.6, .9, 2.2, 3.4, .3, oak, tilt=-16)
box(0, 5.5, 2.9, 2, 1, 3.2, shell, .2)
pane(0, 6.05, 2.8, 1.4, 2.5, 0, dusk)
for a in (.7, 2.4, 4, 5.4):
    bush(7.2*math.cos(a), 7.2*math.sin(a), .5, 1.1)
out('pod', 'Pod house')

# Terrace of pods round a stem: more people on less ground.
lathe(0, 0, [(3.4, -1.5), (2.6, 1), (2.4, 20), (1.6, 23)], shell, 12)
for i in range(6):
    a = math.tau*i/6
    x, y, z = 6.4*math.cos(a), 6.4*math.sin(a), 4.4+2.7*i
    bar((0, 0, z-1.6), (x, y, z-.6), .5, bronze, 5)
    lathe(x, y, [(1.6, z-1), (3.7, z), (3.9, z+1)], shell, 12)
    lathe(x, y, [(3.75, z+1), (3.6, z+2.5)], lamp if i % 2 else dusk, 12, False)
    lathe(x, y, [(4.3, z+2.4), (3.3, z+3.6), (0, z+4.5)], jade if i % 2 else patina, 12)
disc(0, 0, 23, 5.4, 1.4, shell, bronze, 16)
bush(1.5, 1, 24, 1.8)
bush(-1.7, -.6, 24, 1.5)
out('cluster', 'Pods climbing round a stem')

# Umbrella tree.
rng.seed(11)
tube([(0, 0, -1.5), (.5, .2, 6), (-.3, .1, 13), (.2, 0, 19)], 1.9, bark, 8)
for i in range(6):
    a = math.tau*i/6+.3
    x, y = math.cos(a), math.sin(a)
    tube([(3.6*x, 3.6*y, -1), (1.6*x, 1.6*y, 2.4), (.6*x, .6*y, 6)], .7, bark, 5)
    r = 9+rng.random()*3
    tube([(.4*x, .4*y, 14+rng.random()*2), (.55*r*x, .55*r*y, 19), (r*x, r*y, 21.4)], .5, bark, 5)
    leaves(r*x, r*y, 21.6+rng.random()*1.5, 5.6+rng.random()*1.4, 3.2, greens[i % 5], 9)
for i in range(5):
    a = math.tau*i/5
    leaves(4.4*math.cos(a), 4.4*math.sin(a), 23.4+rng.random(), 5.4, 3.4, greens[(i*2) % 5], 9)
leaves(0, 0, 25, 5.4, 3.2, greens[2], 9)
out('tree', 'Giant umbrella tree')

# Glasshouse.
box(0, 0, 0, 12.6, 25, 1.8, shell, .3)
for i in range(6):
    y = (i-2.5)*4.7
    hoop(0, y, .9, 5.8, .5, .6, shell, 14, 0, 180)
hoop(0, 0, .9, 5.6, .16, 23.4, glass, 14, 0, 180)
box(0, 0, 6.7, 1.4, 25, .5, jade)
for s in sides:
    box(s*3.2, 0, 1.4, 2.6, 21, 1, oak)
    box(s*3.2, 0, 1.95, 2.3, 20.6, .16, soil)
    for i in range(7):
        bush(s*3.2, (i-3)*3, 2.4, 1.2)
box(0, 0, 5.6, .3, 20, .2, lamp)
out('glasshouse', 'Seed vault under glass')

# Elevated loop: a straight of the transit line, with a gondola.
for s in (-1,):
    lathe(s*9, 0, [(1.8, -1.5), (1.1, 1), (.7, 5), (.65, 9.6)], shell, 10)
    tube([(s*9, -3.4, 12.6), (s*9, -2.4, 10.4), (s*9, 0, 9.6), (s*9, 2.4, 10.4), (s*9, 3.4, 12.6)], .35, shell, 6)
for k in sides:
    box(0, k*3.2, 12.8, 24, .5, .6, bronze)
    box(0, k*3.2, 13.2, 24, .2, .2, brass)
bar((3, 3.2, 12.6), (3, 3.2, 10.8), .12, steel, 5)
lathe(3, 3.2, [(.5, 6.9), (1.6, 7.6), (1.75, 8.5)], shell, 12)
lathe(3, 3.2, [(1.7, 8.5), (1.6, 9.9)], glass, 12, False)
lathe(3, 3.2, [(1.85, 9.8), (1.2, 10.6), (0, 10.9)], jade, 12)
out('loop', 'Transit loop with a gondola')

# Ring portal: ten metres clear.
hoop(0, 0, 4.6, 6.4, 1.8, 3.4, shell, 28)
hoop(0, 0, 4.6, 5.4, .3, 3.7, jade, 28)
hoop(0, 0, 4.6, 5.9, .3, 3.6, lamp, 20, 10, 170)
box(0, 0, -1, 10, 3.6, 2.2, shell)
for s in sides:
    box(s*6.6, 0, .4, 3.4, 4.6, 2.2, shell, .4)
    bush(s*6.8, 0, 1.9, 1.4)
    hoop(0, s*1.86, 11.4, .9, .24, .1, jade, 14)
out('portal', 'Ring portal')

# Paths.
plate([(-6, -6), (6, -6), (6, 6), (-6, 6)], .05, shell)
for s in sides:
    strip((s*5.4, -6), (s*5.4, 6), 1, .08, greens[1])
    strip((s*4.7, -6), (s*4.7, 6), .2, .09, bronze)
strip((0, -6), (0, 6), 1.2, .08, oak, 2.6, .4)
settle()
out('street', 'Garden walk')

plate([(-6, -6), (6, -6), (6, 6), (-6, 6)], .05, shell)
circle(0, 0, 4.4, .5, .08, jade, 24)
circle(0, 0, 2.2, .25, .08, bronze, 16)
settle()
out('paving', 'Limestone paving')

lathe(0, 0, [(.5, -.4), (.3, .4), (.16, 4.6)], shell, 8)
hoop(0, 0, 5.4, .8, .16, .24, shell, 16)
hoop(0, 0, 5.4, .2, .4, .2, lamp, 8)
box(0, 0, 3.4, .9, .05, 1.8, jade)
moon(0, .04, 3.6, .2)
moon(0, -.04, 3.6, .2)
out('lamp', 'Ring lamp with Assembly banner')

pad(shell, patina, jade, lamp)
moon(0, 0, .08, 2.6, 'flat')
out('pad', 'Survey landing pad')

rng.seed(3)
lathe(0, 0, [(3, -.6), (3.3, .9), (3, 1)], shell, 16)
lathe(0, 0, [(2.9, .7), (2.9, .85)], soil, 16, False)
for i in range(6):
    a = math.tau*i/6
    bush(1.9*math.cos(a), 1.9*math.sin(a), 1.3, .9)
    lathe(2.3*math.cos(a+.5), 2.3*math.sin(a+.5), [(.1, .9), (.3, 1.7), (0, 1.9)], pink, 5)
leaves(0, 0, 2.4, 1.4, 1.8, greens[3], 8)
out('planter', 'Round planter')

# Aerie Station: a great ring round the hangar, and a garden under glass on top.
berth(shell, steel, mint, bronze)
hoop(0, -4, 7, 74, 9, 13, shell, 48)
hoop(0, -4, 7, 69, 1.6, 9, jade, 48)
hoop(0, -4, 7, 79, 1.6, 7, bronze, 48)
hoop(0, 2.7, 7, 74, 2, .6, lamp, 48)
hoop(0, -10.7, 7, 74, 2, .6, lamp, 48)
for i in range(16):
    a = math.tau*(i+.5)/16
    lathe(74*math.cos(a), -4, [(1.5, 7+74*math.sin(a)-5.6), (6.6, 7+74*math.sin(a)-2.4),
                                (6.6, 7+74*math.sin(a)+2.4), (1.5, 7+74*math.sin(a)+5.6)], jade if i % 2 else shell, 12)
for s in sides:
    for z in (0, 14):
        bar((s*38, -4, z), (s*70, -4, z), 1.5, bronze, 8)
    box(s*54, -4, 7, 30, 5, 8, glass)
    for i in range(5):
        box(s*(42+i*6), -4, 7, 1.2, 6.4, 10, shell)
    for k in sides:
        tube([(s*30, -4+k*14, 7+12*k), (s*40, -4+k*8, 7+k*30), (s*44, -4, 7+k*52)], 1.1, shell, 6)
    for i in range(3):
        lathe(s*33.6, (i-1)*15, [(6.2, 20), (5.2, 23.4), (0, 25.6)], jade, 14)
        pane(s*40.1, (i-1)*15, 8, 9, 3.4, 90*s, lamp)
rng.seed(5)
lathe(0, -4, [(28, 19), (28.6, 20.6), (27, 21.6)], shell, 32)
lathe(0, -4, [(26.4, 21), (26.4, 21.4)], soil, 28, False)
for i in range(12):
    a = math.tau*i/12
    r = 12+9*(i % 2)
    x, y = r*math.cos(a), -4+r*math.sin(a)
    bar((x, y, 21), (x, y, 25), .5, bark, 5)
    leaves(x, y, 26, 5.4, 3.4, greens[i % 5], 8)
bar((0, -4, 21), (0, -4, 34), 1.3, bark, 7)
for i in range(5):
    a = math.tau*i/5
    leaves(5*math.cos(a), -4+5*math.sin(a), 34, 6, 3.4, greens[(i+1) % 5], 9)
leaves(0, -4, 36, 5, 3, greens[3], 9)
dome = [(27*math.cos(t), 21.4+24*math.sin(t)) for t in (0, .3, .6, .9, 1.2, 1.4)]
for i in range(16):
    a = math.tau*i/16
    tube([(r*math.cos(a), -4+r*math.sin(a), z) for r, z in dome], .34, shell, 4)
for r, z in (dome[1], dome[3], dome[5]):
    hoop(0, -4, z, r, .6, .5, shell, 32, flat=True)
lathe(0, -4, [(4.6, 45), (3, 47), (1, 58), (.2, 66)], shell, 12)
lathe(0, -4, [(26, -9), (30, -6.2), (30, -5.8)], shell, 28)
lathe(0, -4, [(20, -17), (24, -13), (26, -9)], jade, 28)
lathe(0, -4, [(20.2, -20), (20.2, -17)], lamp, 28, False)
lathe(0, -4, [(9, -34), (17, -26), (20, -20)], shell, 24)
lathe(0, -4, [(.3, -58), (2.4, -44), (5, -37), (9, -34)], bronze, 16)
hoop(0, -4, -40, 13, 1.2, 1.2, shell, 28, flat=True)
for i in range(4):
    a = math.tau*(i+.5)/4
    bar((4*math.cos(a), -4+4*math.sin(a), -39), (13*math.cos(a), -4+13*math.sin(a), -40), .4, bronze, 5)
out('station', 'Orbital ring and garden dome round the hangar')

finish_kit()
