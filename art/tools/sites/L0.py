#!/usr/bin/env python3
"""Red Trestle, the Kiln League's capital: writes server/data/frontier/sites/L0.json and checks it.

    python3 art/tools/sites/L0.py            write the site, then check it
    python3 art/tools/sites/L0.py --check    only check the file as it stands

The format is docs/FRONTIER.md "The site file": metres east and north of the node, yaw a compass bearing of
a piece's front, heights over the node. What the checks ask of it:
  - no two pieces overlap (their solids, except the pairs in JOINED), and none stands on a resource node;
  - the space before every door is free, and roads are clear up to 4.4 m;
  - a truck of 8 x 2.8 m that turns on 10 m gets from the main road to every bay and to every haul stop;
  - people stand and walk on free ground.
"""
import functools
import heapq
import json
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'server/data/frontier/sites/L0.json'
K = 'struct.league.'

level, cut, roads, put, people, nodes, stops = [], [], [], [], [], [], []


# ---- laying out ------------------------------------------------------------------------------------

def pad(e0, e1, n0, n1, h=0.):
    level.append(dict(east=(e0+e1)/2, north=(n0+n1)/2, width=e1-e0, depth=n1-n0, height=h, yaw=0))


def road(width, *points):
    roads.append(dict(width=width, points=[[*p, 0] if len(p) == 2 else [*p] for p in points]))


def P(name, e, n, yaw=0., h=0.):
    put.append(dict(id=name if name.startswith('struct.') else K+name, east=round(e, 2), north=round(n, 2),
                    yaw=round(yaw % 360, 1), height=round(h, 2)))


def loosen(since):
    """What was put since then stands on the ground as it is there: it is written without a height."""
    for p in put[since:]:
        if p['id'][len(K):] != 'bluff':
            p['loose'] = True


def row(name, a, b, step, yaw, h=0.):
    """Pieces in a row from a to b, one each `step` metres."""
    d = math.dist(a, b)
    k = max(1, round(d/step))
    for i in range(k+1 if d else 1):
        P(name if isinstance(name, str) else name[i % len(name)], a[0]+(b[0]-a[0])*i/k, a[1]+(b[1]-a[1])*i/k, yaw, h)


def along(name, points, step, h=0., flip=False):
    """Long pieces end to end along a line, their fronts to its left (flip: to its right)."""
    for a, b in zip(points, points[1:]):
        d = math.dist(a, b)
        k = max(1, int(d/step+.02))
        yaw = math.degrees(math.atan2(a[1]-b[1], b[0]-a[0]))+(180 if flip else 0)
        for i in range(k):
            t = (i+.5)/k
            P(name, a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, yaw, h)


def who(kind, e, n, yaw=0., route=(), h=0.):
    p = dict(**{'def': 'npc.haven.'+kind}, east=e, north=n, yaw=yaw, height=h)
    if route:
        p['route'] = [[*q, h] for q in route]
    people.append(p)


def stop(e, n, yaw):
    """Where a truck halts that is no bay of a building."""
    stops.append((e, n, yaw))


RIFT = [(300, 392), (292, 334), (275, 226), (299, 136), (281, 63), (288.5, 0), (297, -74), (271, -148), (290, -218), (238, -334), (222, -386)]


def rim(n, side):
    """East of the edge of the rift at north n."""
    for a, b in zip(RIFT, RIFT[1:]):
        if b[1] <= n <= a[1]:
            t = (n-a[1])/(b[1]-a[1])
            c = math.hypot(b[0]-a[0], b[1]-a[1])/abs(b[1]-a[1])
            return a[0]+(b[0]-a[0])*t+side*42*c


def lay():
    ground()
    streets()
    landing()
    housing()
    union()
    patterns()
    lifts()
    foundry()
    mill()
    basins()
    quarry()
    exchange()
    trail()
    crossing()
    infill()
    folk()
    crowd()
    racks()
    plots()
    cliffs()
    yards()
    lamps()
    verges()
    green()
    kerbs()
    colours()
    garrison()
    jobs()


def ground():
    pad(-142, 142, -150, 148)                      # the port and its ring road
    pad(69, 187, 154, 238)                         # pattern shops
    pad(140, 254, 104, 156)                        # head of the lifts
    pad(-84, 62, 146, 240)                         # north quarter
    pad(-236, -108, 156.9, 178.9, 4)               # shift housing, three terraces
    pad(-236, -108, 180.7, 202.6, 8)
    pad(-236, -108, 204.4, 227, 12)
    pad(-236, -108, 143, 155.2)
    pad(-270, -231.9, 54, 106, 4)                  # the union hall over its square
    pad(-230.7, -142, 40, 120)
    pad(-300, -140, -154, -36)                     # mill
    pad(-330, -138, 6, 39)                         # both sides of the road to Auger
    pad(-270, -138, -35, -6)
    pad(-129, -95, -219, -178, 8)                  # basins, each four metres under the last
    pad(-163.4, -129.9, -219, -178, 4)
    pad(-230, -164.4, -219, -178)
    pad(-200, -100, -172, -141)
    pad(-230, -82, -256, -221)
    pad(-345, -231, -276, -165)                    # quarry
    pad(43, 146, -250, -178)                       # exchange
    pad(58, 146, -178, -130)
    pad(147, 236, -250, -92)                       # foundry
    pad(140, 246, -74, -6)                        # weigh house
    pad(138, 184, 6, 100)
    pad(-62, 40, -262, -148)                       # south quarter
    pad(-83, -62, -262, -138)
    pad(338, 407, -34, 34)                         # the far bank
    # The rift: walls of 2.5 to 1, 84 m from edge to edge, a stream at the bottom.
    cut.append(dict(points=[list(p) for p in RIFT], width=53.6, depth=-38))
    # One polygon: of a wet line each length would throw its bank across the next one's bed.
    bend = [(rim(n, 0)+9*math.sin(n/31)+4*math.sin(n/11), n) for n in range(384, -385, -16)]
    wide = [4.4+1.8*math.sin(i*1.3) for i in range(len(bend))]
    cut.append(dict(polygon=[[e-w, n] for (e, n), w in zip(bend, wide)]+[[e+w, n] for (e, n), w in zip(bend, wide)][::-1], depth=-39.8, water=-38.4))
    # The lifts' pit, and two benches from it down to the stream.
    cut.append(dict(polygon=[[186, 28], [262, 26], [266, 74], [250, 76], [186, 76]], depth=-26))
    cut.append(dict(polygon=[[236.5, 26], [266, 26], [266, 40], [236.5, 40]], depth=-30))
    cut.append(dict(polygon=[[247, 26], [266, 26], [266, 40], [247, 40]], depth=-34))
    cut.append(dict(polygon=[[-212, -209], [-204, -209], [-204, -193], [-212, -193], [-226, -198], [-226, -204]], depth=-1.8, water=-.6))
    q = [[-292+44*math.cos(a)*(1+.1*math.sin(3*a)), -219+40*math.sin(a)*(1+.08*math.cos(5*a))] for a in (math.tau*i/14 for i in range(14))]
    cut.append(dict(polygon=q, depth=-6))
    q = [[-303+23*math.cos(a)*(1+.12*math.sin(2*a+1)), -226+22*math.sin(a)] for a in (math.tau*i/10 for i in range(10))]
    cut.append(dict(polygon=q, depth=-10))


def streets():
    ring = [(131*math.sin(math.tau*i/32), 131*math.cos(math.tau*i/32)) for i in range(33)]
    road(13, *ring)
    road(13, (-380, 40), (-293, 0), (-131, 0))
    road(13, (131, 0), (246, 0))
    road(13, (331, 0), (380, 0))
    road(4, (0, -100), (0, -241), (27, -330))                                                      # the trail to Scoria
    road(9, (72.8, 108.9), (74, 150), (74, 196), (180, 196), (180, 128))                         # pattern shops
    road(9, (108.9, 72.8), (150, 119), (180, 128))
    road(6.4, (180, 128), (236, 128), (243, 131), (246, 138), (243, 145), (236, 148), (180, 148))  # under the lifts
    road(9, (108.9, -72.8), (146, -106), (163, -122), (163, -196), (156, -201), (60, -201), (50, -190), (50.1, -121))    # foundry and exchange
    road(6, (163, -196), (166, -212), (212, -212), (219, -215), (222, -222), (219, -229), (212, -232), (172, -232), (165, -225), (163, -212), (163, -196))
    road(6, (168, 0), (169, -26), (175, -40), (184, -46), (222, -46), (230, -42), (233, -32), (233, 0))    # over the scale
    road(9, (-121, -50), (-150, -62), (-205, -62), (-205, -144), (-160, -144), (-104, -140), (-92.6, -92.6))              # mill
    road(8, (-205, -62), (-214, -49), (-272, -49), (-281, -58), (-281, -134), (-272, -145), (-205, -144))
    road(8, (-205, -144), (-222, -168), (-241, -184, 0), (-262, -197, -6))                            # down into the quarry
    road(7, (-92.6, 92.6), (-101, 120), (-101, 144), (-101, 167, 4), (-101, 190, 8), (-101, 200, 8))   # up the terraces


FLAT = ('paving', 'path', 'pad', 'rails', 'yard', 'yardbig', 'yardhalf', 'kerb', 'ruts',
        'yardlong', 'yardstrip', 'yardwide', 'shoulderlong', 'shoulder', 'shoulderhalf', 'shoulderslim', 'lanelong', 'lane', 'lanehalf',
        'rimlong', 'rim', 'rimhalf', 'patch', 'patchsmall')
ROCK = ('crag', 'cragtall', 'boulders', 'bluff')
EAST = (380, 0), (407, 2.2), 6.5                                # the road to Anvil beyond our own: the network lays it
DROP = {('store', -195, -233)}                                # what the checks threw out of plots()


def landing():
    zone = json.loads((ROOT/'server/data/frontier/zones/crossing.json').read_text())
    for n in (31, 61, 91):
        P('pad', 0, n)
    P('pad', -34, 60)
    P('shelter', -53, 60, 90)
    for p in zone['props']:                                # the ring stands where the ramparts stood, a step further out
        if p['asset'].endswith('.rampart'):
            e, _, n = p['pos']
            k = 102/math.hypot(e, n)
            P('arcade', e*k, n*k, p['yaw'])
    for i in range(-7, 8):
        for j in range(-7, 8):
            if math.hypot(i*12, j*12) < 88:
                P('paving', i*12, j*12)
    P('terminal', -44, -34, 90)
    P('monument', 0, -27)
    P('tower', 0, -46)
    P('flatslong', 40, -43, 270)
    P('store', 42, -14, 270)
    P('mess', -40, 0, 90)
    P('stove', 45, 36)
    # The services keep their places at n -12.5; each has a stall behind it.
    for i, e in enumerate((-13, -6.5, 0, 6.5, 13)):
        P(('stalltools', 'stall')[i % 2], e, -17, 0)
    # A small belt that feeds the stove: heap, rise, two lengths, a transfer house, one length west.
    P('orepile', 68, -9)
    P('beltrise', 66, 1, 90)
    P('belt', 66, 13, 90)
    P('belt', 66, 25, 90)
    P('transfer', 66, 34)
    P('belt', 57, 34, 0)
    # The market east of the pads, two rows face to face.
    for i, n in enumerate((8, 14.2, 20.4, 26.6)):
        P(('stall', 'stalltools', 'stall', 'stall')[i], 23, n, 90)
        P(('stalltools', 'stall', 'stall', 'stalltools')[i], 33.6, n, 270)
    for e, n in ((-20, 12), (-20, 26), (-26, 34), (18, 44), (18, 76), (-18, 78), (-16, 46), (-24, -58), (24, -60), (-10, -62), (10, -62)):
        P('planter', e, n)
    for e, n, t in ((-20, 16.2, 0), (-20, 21.8, 180), (-22, 38, 0), (22, 44, 90), (22, 76, 90), (-22.4, 78, 270), (-24, -53.6, 0), (24, -55.6, 0),
                    (-7, -20.7, 0), (-6.5, -31, 90), (6.5, -31, 270)):
        P('seat', e, n, t) if abs(e) > 7.5 or n < -25 else None
    for e, n, t in ((-60, -8, 90), (-60, 4, 90), (-63, 28, 70), (-70, 44, 60), (60, -34, 270), (62, -20, 270), (30, 60, 200), (38, 70, 220),
                    (54, 62, 250), (-20, 92, 160), (22, 95, 200), (72, 40, 270), (-74, -44, 60), (-60, -62, 40), (58, -62, 320)):
        P(('crates', 'freight', 'trailer', 'crates', 'coils')[int(abs(e)+abs(n)) % 5], e, n, t)
    for e, n in ((-26, 18), (26, 36), (-26, -10), (26, -8), (-14, -36), (14, -36), (-24, 86), (24, 86), (-54, 34), (56, 50), (-72, 14), (76, 8), (-30, -66), (30, -70), (0, -80)):
        P('lamppost', e, n, 30)
    for e, n in ((-78, 52), (78, -34), (-40, 82), (44, 82)):
        P('flood', e, n, 45)


def housing():
    e0, e1 = -236, -108
    stairs = {155.2: (-160, -112), 179.4: (-194, -138), 203.2: (-160, -212)}
    for i, (n, at) in enumerate(stairs.items()):
        h = i*4
        for e in at:
            P('steps', e, n-1, 180, h)
        edges = [e0, *(x for e in sorted(at) for x in (e-3.4, e+3.4)), e1]
        for a, b in zip(edges[::2], edges[1::2]):
            if b-a > 3:
                along('retain', [(a, n), (b, n)], 8, h, flip=True)
    for i, (n, homes) in enumerate(((168.5, (('flats', -224), ('flatslong', -194), ('flats', -160), ('flatstower', -136))),
                                    (192, (('flatstower', -226), ('flats', -204), ('flats', -174), ('flatslong', -142))),
                                    (216.5, (('flats', -222), ('flatstower', -200), ('flatslong', -174), ('flats', -145), ('flatstower', -123))))):
        for name, e in homes:
            P(name, e, n, 180, 4+4*i)
    for i, (e, n) in enumerate(((-114, 168), (-116, 190), (-210, 167), (-189.4, 193), (-159.6, 191), (-157, 219), (-209.2, 217))):
        h = 4 if n < 180 else 8 if n < 204 else 12
        P('planter' if i % 2 else 'tree', e, n, 0, h)
    for e, n, h, t in ((-148, 163.5, 4, 0), (-217, 187, 8, 0), (-158, 186, 8, 90), (-188, 208, 12, 0), (-133, 209, 12, 0)):
        P('seat', e, n, t, h)
    for e, n, h in ((-207, 160.5, 4), (-148, 160, 4), (-126, 184.5, 8), (-196, 184.5, 8), (-165, 208.5, 12), (-135, 206.8, 12), (-210, 208, 12)):
        P('lamppost', e, n, 0, h)
    for e in (-188, -174):
        P('stall', e, 148.5, 0)
        P('stalltools', e+7, 148.5, 0)
    P('mess', -208, 145, 180)
    P('cabin', -228, 141, 180)
    P('sign', -110, 147)
    P('crates', -146, 150, 30)
    P('trailer', -132, 150, 80)


def union():
    P('hall', -252, 80, 90, 4)
    for n in (73, 80, 87):
        P('steps', -228.4, n, 90)
    along('retain', [(-231, 69.6), (-231, 54)], 7.8, 0, flip=True)
    along('retain', [(-231, 106), (-231, 90.4)], 7.8, 0, flip=True)
    P('retainend', -231.6, 53.4)
    P('retainend', -231.6, 106.6)
    for e in (-218, -206, -194):
        for n in (68, 80, 92):
            P('paving', e, n)
    P('monument', -200, 80, 90)
    for e, n in ((-212, 70), (-212, 90), (-190, 65), (-190, 95)):
        P('planter', e, n)
    for e, n, t in ((-208, 90, 0), (-208, 70, 180), (-190, 73, 90), (-190, 87, 90)):
        P('seat', e, n, t)
    P('flatslong', -206, 112, 180)
    P('mess', -177, 108, 180)
    P('flats', -204, 49, 0)
    P('store', -172, 74, 270)
    P('cabin', -176, 46, 0)
    for e, n, t in ((-184, 60, 90), (-184, 96, 90)):
        P('stall', e, n, t)
    for e, n in ((-219, 60), (-219, 100), (-184, 80), (-160, 58)):
        P('lamppost', e, n, 90)
    P('tree', -258, 60, 0, 4)
    P('tree', -258, 101, 0, 4)
    P('seat', -234, 60, 90, 4)
    P('seat', -234, 100, 90, 4)


def patterns():
    for (a, e), b in zip((('shop', 94), ('store', 128), ('shop', 162)), ('loft', 'shop', 'store')):
        P(a, e, 178.5, 0)
        P(b, e, 214.5, 180)
    for e in (111, 145):
        P('crates', e, 183, e)
        P('beams', e, 176, 90)
        P('crates', e, 216, e)
    P('crates', 78.5, 207, 20)
    P('coils', 181, 211, 90)
    P('silo', 128, 160, 0)
    P('tank', 110, 160, 0)
    P('tank', 110, 155, 0)
    row('pipes', (92, 164), (92, 164), 12, 0)
    P('freight', 146, 160, 0)
    P('freight', 146, 156, 0)
    P('gas', 112, 236, 0)
    P('gas', 127, 236, 0)
    for e in (84, 146, 162):
        P('cabin', e, 233, 180)
    P('sign', 80, 189, 180)
    for e in (79, 104, 145, 175):
        P('lamppost', e, 190 if e < 170 else 202, 0)


def lifts():
    for e in (200, 225):
        P('lift', e, 92, 0)
        stop(e, 128, 90)
    P('cabin', 167, 160, 0)
    P('shed', 190, 158, 180)
    P('orepile', 160, 112.6)
    # Ore from here over the main road to the melt: the long belt.
    P('beltrise', 160, 102, 270)
    for n in range(90, 17, -12):
        P('belt', 160, n, 270)
    P('beltspan', 160, 0, 270)
    for n in range(-18, -91, -12):
        P('belt', 160, n, 270)
    P('transfer', 160, -99)
    for e in (169, 181, 193):
        P('belt', e, -99, 180)
    P('transfer', 202, -99)
    for n in (-108, -120):
        P('belt', 202, n, 270)
    P('transfer', 202, -129)
    P('digger', 206, 32, 100, -26)                              # the pit
    P('orepile', 218, 31, 0, -26)
    P('orepile', 243, 70, 40, -26)
    P('spoil', 243, 58, 40, -26)
    P('skip', 228, 32, 90, -26)
    P('skip', 212.6, 46, 0, -26)
    P('skip', 212.6, 66, 0, -26)
    row('rails', (191, 63), (191, 70), 8, 0, -26)
    P('cart', 191, 70, 0, -26)
    P('adit', 188, 53, 90, -26)
    P('flood', 240, 46, 0, -26)
    P('flood', 189, 34, 0, -26)
    for e, h in ((236.4, -30), (246.9, -34), (257.4, -38)):    # the way down to the stream
        P('steps', e, 32.4, 90, h)
    along('guard', [(175, 86), (175, 54)], 8, flip=True)
    along('guard', [(174.4, 40), (174.4, 16)], 8, flip=True)
    along('guard', [(176, 15), (240, 15)], 8)
    for e, n, t in ((243, 114, 0), (243, 104, 90), (186, 112, 90)):
        P(('crates', 'coils', 'beams')[int(e) % 3], e, n, t)


def foundry():
    P('foundry', 200, -158, 270)
    P('shop', 184, -115.4, 270)
    P('stacks', 196, -192, 0)
    P('stove', 217, -194, 60)
    P('hopper', 189, -212, 0)
    stop(189, -212, 90)
    P('orepile', 201, -222, 30)
    P('silo', 224, -118, 90)
    P('tank', 221, -100, 0)
    P('coils', 175, -138, 90)
    P('beams', 175, -181, 90)
    P('freight', 172, -190, 90)
    P('gantry', 152, -150, 90)
    P('beams', 152, -160, 0)
    P('coils', 152, -140, 0)
    P('crates', 152, -131, 0)
    P('beams', 152, -168, 0)
    P('cabin', 150, -186, 90)
    P('loft', 188, -245, 0)
    P('store', 218, -246, 0)
    for n in (-176, -126, -150):
        P('lamppost', 169.4, n, 90)


def mill():
    P('mill', -246, -95, 90)
    for n in (-126, -116, -92):
        P(('beams', 'coils', 'beams')[int(-n) % 3], -218, n, 90)
    P('orepile', -190, -78)
    P('scrap', -190, -88)
    P('gantry', -181, -112, 90)
    P('beams', -181, -119, 0)
    P('coils', -181, -103.6, 0)
    P('shed', -190, -132, 180)
    P('store', -170, -82, 90)
    P('cabin', -290, -120, 90)
    P('cabin', -290, -96, 90)
    P('shed', -290, -76, 90)
    P('silo', -236, -40, 0)
    P('silo', -252, -40, 0)
    P('tank', -266, -40, 0)
    for n in (-126, -98, -70):
        P('lamppost', -211, n, 90)


def basins():
    for i, e in enumerate((-112, -146.5, -181)):
        P('basin', e, -201, 270, 8-4*i)
    P('pump', -150, -160, 0)
    P('cooler', -124, -158, 0)
    P('cooler', -176, -162, 0)


def quarry():
    P('digger', -284, -200, 200, -6)
    P('digger', -304, -224, 60, -10)
    P('orepile', -268, -224, 0, -6)
    P('orepile', -312, -232, 0, -10)
    P('spoil', -276, -238, 0, -6)
    P('steps', -283.4, -218, 270, -10)
    P('trailer', -270, -206, 300, -6)
    P('spoil', -237, -222, 10)
    P('orepile', -240, -236)
    P('transfer', -252, -246)
    P('cabin', -246, -262, 0)
    P('shed', -262, -268, 0)
    P('flood', -256, -180)
    P('adit', -331, -219, 90, -6)
    stop(-266, -199.5, 60)


def exchange():
    P('exchange', 91, -226, 0)
    for e, n in ((120, -216), (128, -222), (120, -230), (60, -218), (56, -228), (132, -234)):
        P('scrap', e, n, e*7)
    P('loft', 84, -184.5, 180)
    P('shed', 104, -186, 180)
    P('cabin', 118, -187, 180)
    P('crates', 64, -190, 0)
    P('freight', 131, -190, 0)
    P('skip', 138, -190, 0)
    P('freight', 131, -186, 0)
    P('trailer', 65, -210, 90)


def trail():
    """The workers' street along the way south."""
    for e, n, name, t in ((-14, -152, 'mess', 90), (-15, -174.6, 'flats', 90), (-15, -192.6, 'cabin', 90), (-17, -211.6, 'shop', 90), (-14, -232, 'cabin', 90),
                          (14, -149, 'cabin', 270), (14, -160.6, 'cabin', 270), (17, -182, 'loft', 270), (14, -203, 'cabin', 270), (16, -222, 'flats', 270),
                          (14, -240, 'shed', 270)):
        P(name, e, n, t)
    for e, n in ((-41, -169), (-41, -185)):
        P('gas', e, n)
    P('silo', -46, -204, 90)
    P('tank', -46, -218, 90)
    P('tank', -42, -218, 90)
    P('stall', 6.5, -172, 270)
    P('stalltools', -6.5, -181, 90)
    P('sign', 4, -246)
    for n in (-144, -160, -174, -206, -224):
        P('lamppost', 4.2 if n % 4 else -4.2, n, 0)


def crossing():
    for i, clerk in enumerate(('quartermaster', 'bank', 'workbench', 'forge', 'dispatcher')):       # each before its stall
        people.append({'def': 'npc.'+clerk, 'east': 6.5*(i-2), 'north': -14.8, 'yaw': 0, 'height': 0.})
    P('viaduct', 294, 0, 0, .1)               # its deck lies on the ground at both ends
    P('weigh', 205, -50, 0)
    P('portal', -262, 0, 90)
    P('checkpoint', -276, 10.8, 270)
    P('checkpoint', 362, -10.8, 90)
    P('cabin', 370, 14, 180)
    P('cabin', 384, 15, 180)
    P('shed', 372, -17, 0)
    P('silo', 352, 22, 0)
    P('crates', 384, -14, 0)
    P('flood', 356, -26)
    P('shed', 178, -58, 0)
    P('crates', 187, -66, 0)
    P('freight', 192, -64, 0)
    P('cabin', 240, -58, 270)
    along('guard', [(204, -8.4), (228, -8.4)], 8)
    along('guard', [(234, 8.4), (218, 8.4)], 8)


def infill():
    # West of the ring, both sides of the road to Auger.
    for e, n, name, t in ((-150, -18, 'loft', 0), (-178, -20, 'shop', 0), (-206, -19, 'store', 0), (-232, -18, 'cabin', 0), (-246, -19, 'shed', 0),
                          (-226, 17, 'loft', 180), (-198, 16, 'store', 180), (-172, 16, 'cabin', 180),
                          (-258, 25, 'cabin', 90), (-300, 32, 'orepile', 0)):
        P(name, e, n, t)
    # North.
    for e, n, name, t in ((-66, 160, 'flatslong', 180), (-40, 158, 'cabin', 180), (-8, 158, 'loft', 180), (18, 157, 'cabin', 180), (48, 161, 'store', 270),
                          (-71, 192, 'flats', 180), (-50, 192, 'flatstower', 180), (-14, 188, 'pump', 180), (12, 190, 'cooler', 90), (48, 190, 'shop', 270),
                          (-71, 216, 'mess', 180), (-43, 219, 'store', 180), (-14, 216, 'gas', 0), (4, 216, 'gas', 0), (26, 214, 'silo', 0), (50, 214, 'flats', 270),
                          (-30, 236, 'cabin', 180), (-6, 235, 'shed', 180), (30, 233, 'loft', 180), (60, 234, 'cabin', 180)):
        P(name, e, n, t)
    # East, between the ring and the pit.
    for e, n, name, t in ((148, 24, 'cabin', 90), (146, 62, 'loft', 90), (146, 86, 'cabin', 90), (167.5, 25, 'shed', 180), (170, 64, 'tank', 90), (170, 55, 'tank', 90),
                          (169, 80, 'silo', 90), (147, 41, 'shed', 90), (172, 100, 'crates', 0)):
        P(name, e, n, t)
    # South of the main road.
    for e, n, name, t in ((146, -20, 'shed', 0), (148, -60, 'store', 90), (146, -80, 'cabin', 90), (184, -78, 'silo', 0), (204, -80, 'gas', 0), (222, -76, 'tank', 0),
                          (224, -71, 'tank', 0), (190, -88, 'coils', 0)):
        P(name, e, n, t)
    for e, n, name, t in ((112, -141, 'flats', 0), (84, -160, 'shop', 90), (123, -164, 'store', 90), (70, -136, 'cabin', 320), (106, -169, 'tank', 0), (106, -173, 'tank', 0)):
        P(name, e, n, t)
    for e, n, name, t in ((-76, -148, 'store', 0), (-72, -176, 'loft', 90), (-76, -203, 'flats', 90), (-72, -227, 'store', 90), (-118, -232, 'shed', 0), (-146, -232, 'cabin', 0),
                          (-96, -240, 'silo', 0)):
        P(name, e, n, t)


# ---- what fills the ground between --------------------------------------------------------------------

def inside(e, n, h):
    """On ground that is levelled at h."""
    return h == 0 and math.hypot(e, n) < 140 or any(abs(e-p['east']) <= p['width']/2 and abs(n-p['north']) <= p['depth']/2 and p['height'] == h for p in level)


def racks():
    """Pipes on their racks between the works: over the yards and across the streets."""
    b = Ground()
    for a, c in (((-160, -147), (-112, -147)), ((-226, -31), (-178, -31)), ((100, 209), (172, 209)), ((-80, 206), (-8, 206)), ((-54, -254), (-54, -194)),
                 ((139, -120), (139, -192)), ((142, 14), (190, 14))):
        d = math.dist(a, c)
        yaw = 0 if a[1] == c[1] else 90
        k = round(d/12)
        for i in range(k):
            e, n = a[0]+(c[0]-a[0])*(i+.5)/k, a[1]+(c[1]-a[1])*(i+.5)/k
            if b.clear('pipes', e, n, yaw, 0, .3):
                b.add('pipes', e, n, yaw, 0)


PLOTS = (((-84, 62, 146, 240, 0), ('cabin', 'shed', 'flats', 'store', 'shop', 'mess', 'tank', 'silo', 'cabin', 'gas', 'loft'), 22),
         ((69, 187, 154, 238, 0), ('shop', 'store', 'loft', 'cabin', 'shed', 'silo', 'tank', 'gas'), 14),
         ((140, 254, 104, 156, 0), ('shed', 'cabin', 'tank'), 6),
         ((-230, -140, 40, 120, 0), ('flats', 'mess', 'cabin', 'shed', 'store'), 9),
         ((-236, -110, 156.9, 178.9, 4), ('cabin', 'shed'), 4), ((-236, -110, 180.7, 202.6, 8), ('cabin', 'shed'), 4), ((-236, -110, 204.4, 227, 12), ('cabin', 'shed'), 4),
         ((-330, -138, 8, 39, 0), ('cabin', 'shed', 'store', 'tank', 'loft', 'cabin'), 12),
         ((-270, -138, -35, -8, 0), ('cabin', 'shed', 'tank', 'silo'), 8),
         ((-291, -140, -154, -36, 0), ('store', 'shop', 'cabin', 'silo', 'cooler', 'shed', 'tank', 'stacks', 'gas'), 20),
         ((-200, -100, -172, -141, 0), ('cabin', 'shed', 'tank'), 6), ((-230, -92, -256, -221, 0), ('cabin', 'store', 'shed', 'cooler', 'tank'), 9),
         ((43, 146, -250, -130, 0), ('store', 'shop', 'cabin', 'shed', 'flats', 'silo', 'tank', 'cooler'), 20),
         ((147, 236, -250, -92, 0), ('store', 'silo', 'stacks', 'cooler', 'shed', 'cabin', 'gas', 'tank', 'pump'), 20),
         ((140, 246, -74, -10, 0), ('shed', 'store', 'cabin', 'tank', 'silo'), 12),
         ((138, 184, 14, 100, 0), ('cabin', 'shed', 'tank', 'store', 'silo'), 9),
         ((-62, 40, -262, -148, 0), ('cabin', 'flats', 'shed', 'mess', 'store', 'loft', 'tank', 'gas'), 20),
         ((-83, -62, -262, -138, 0), ('cabin', 'shed', 'tank'), 5), ((338, 402, -34, 34, 0), ('cabin', 'shed', 'store', 'silo'), 8))


def plots():
    """More houses and plant wherever a district still has room: front to the nearest street."""
    b, rng = Ground(), random.Random(12)
    ways = [(q[:2], w[:2], r['width']/2) for r in roads for q, w in zip(r['points'], r['points'][1:])]
    for (e0, e1, n0, n1, h), kinds, k in PLOTS:
        for i in range(k):
            name, best = kinds[i % len(kinds)], None
            for _ in range(320):
                e, n = round(rng.uniform(e0+3, e1-3)), round(rng.uniform(n0+3, n1-3))
                near = min(ways, key=lambda w: seg((e, n), w[0], w[1])-w[2])
                d = seg((e, n), near[0], near[1])-near[2]
                if best and d >= best[0]:
                    continue
                q, w = near[0], near[1]
                l = (w[0]-q[0])**2+(w[1]-q[1])**2
                t = max(0, min(1, ((e-q[0])*(w[0]-q[0])+(n-q[1])*(w[1]-q[1]))/l))
                yaw = round(math.degrees(math.atan2(q[0]+(w[0]-q[0])*t-e, q[1]+(w[1]-q[1])*t-n))/90)*90 % 360
                if (name, e, n) in DROP or not b.dry(e, n, 9):
                    continue
                me = dict(id=K+name, east=e, north=n, yaw=yaw, height=h)
                if not all(inside(*world(me, *c), h) for c in plot(K+name)) or not b.clear(name, e, n, yaw, h, 2.2):
                    continue
                ok = True
                for p in solids(K+name)[1]:                             # room before its own doors
                    kind = p['name'].split('.')[0]
                    if kind in ('door', 'bay') and p['pos'][1] < 1:
                        f = math.radians(p['yaw'])
                        for s in ((1.2, 2.6) if kind == 'door' else (3, 7, 11)):
                            c = world(me, p['pos'][0]+s*math.sin(f), p['pos'][2]+s*math.cos(f))
                            ok &= b.open(*c, 1 if kind == 'door' else 2.2, h) and inside(*c, h)
                if ok:
                    best = (d, e, n, yaw)
            if best:
                b.add(name, *best[1:], h)
                made.append((name, *best[1:3]))


made = []


def cliffs():
    """Red rock where the ground breaks off: along the rift and down its walls, round the quarry, behind the terraces."""
    b, rng = Ground(), random.Random(77)

    def put_(name, e, n, yaw, h, by=1.5):
        me = dict(id=K+name, east=e, north=n, yaw=yaw, height=h)
        r = reach(K+name)
        if any(seg((e, n), p, q) < w+r*.8+1 for p, q, w in b.lines):
            return
        for i in range(int((e-r-6)//20), int((e+r+6)//20)+1):
            for j in range(int((n-r-6)//20), int((n+r+6)//20)+1):
                for p, _ in b.items.get((i, j), ()):
                    if p['id'][len(K):] in ROCK:
                        if name != 'bluff' and math.hypot(p['east']-e, p['north']-n) < 6:
                            return
                    elif any(d['name'].startswith(('door', 'bay')) and math.dist(world(p, d['pos'][0]+3*math.sin(math.radians(d['yaw'])), d['pos'][2]+3*math.cos(math.radians(d['yaw']))), (e, n)) < r+2
                             for d in solids(p['id'])[1]):
                        return
                    elif any(min([away(q, c) for c in m]+[away(m, c) for c in q]) < by for q, _, _ in boxes(p) for m, _, _ in boxes(me)):
                        return
        b.add(name, e, n, yaw, h)
    for side in (-1, 1):
        for back, h, step in ((0, -8.2, 24), (-4.6, -20, 25), (-9.4, -31.5, 26)):         # three tiers of cliff, their fronts to the stream
            n = 384-rng.uniform(0, 14)
            while n > -384:
                a, c = rim(max(-385, n-6), side), rim(min(391, n+6), side)
                yaw = math.degrees(math.atan2(-side, 0))+math.degrees(math.atan2(c-a, 12))
                lift_ = side < 0 and 8 < n < 176 and (n < 96 or h < -9)
                if not lift_ and abs(n) > 30:
                    put_('bluff', rim(n, side)+side*(back-2.6), n, yaw+rng.uniform(-9, 9), h+rng.uniform(-1, .6), .4)
                n -= step*rng.uniform(.9, 1.1)
        n, since = 380, len(put)
        while n > -380:                                                 # and loose rock along the edge
            if abs(n) > 26 and not (side < 0 and 8 < n < 96):
                put_(rng.choice(('crag', 'boulders', 'boulders')), rim(n, side)+side*rng.uniform(5, 14), n, rng.uniform(0, 360), -1)
            n -= rng.uniform(16, 34)
        loosen(since)
    since = len(put)
    for i in range(26):                                                  # the quarry's edge
        a = math.tau*i/26
        e, n = -292+56*math.cos(a)*(1+.08*math.sin(3*a)), -219+51*math.sin(a)*(1+.06*math.cos(5*a))
        put_(('crag', 'boulders', 'cragtall', 'crag')[i % 4], e, n, 90-math.degrees(a)+rng.uniform(-20, 20), -1.4)
    for i in range(90):                                                  # out of town
        a = math.tau*i/90+rng.uniform(-.03, .03)
        e, n = (300+rng.uniform(0, 40))*math.sin(a), (268+rng.uniform(0, 30))*math.cos(a)
        if e < 215:
            put_(rng.choice(('crag', 'cragtall', 'boulders')), e, n, rng.uniform(0, 360), -2)
    for i in range(14):                                                  # behind the top terrace
        put_(('cragtall', 'crag')[i % 2], -238+i*10, 236+rng.uniform(0, 5), rng.uniform(-20, 20), 6)
    loosen(since)


def yards():
    """Rolled ground round whatever is worked in."""
    b = Ground()
    small = ('brush', 'tree', 'planter', 'seat', 'lamppost', 'flood', 'guard', 'arcade', 'viaduct', 'lift', 'sign', *ROCK)
    near = {}
    for p in put:
        name = p['id'][len(K):]
        if p['id'].startswith(K) and name not in small and not flat(p) and p.get('height', 0) == 0:
            r = reach(p['id'])
            for i in range(int((p['east']-r-8)//20), int((p['east']+r+8)//20)+1):
                for j in range(int((p['north']-r-8)//20), int((p['north']+r+8)//20)+1):
                    near.setdefault((i, j), []).append([m for m, lo, _ in boxes(p) if lo < 3])
    done = set()
    laid = [p for p in put if p['id'][len(K):] in ('paving', 'path', 'pad')]

    def wanted(e, n, half):
        c = [(e+x*half, n+y*half) for x in (-1, 0, 1) for y in (-1, 0, 1)]
        if not all(inside(e+x*(half+4), n+y*(half+4), 0) for x in (-1, 0, 1) for y in (-1, 0, 1)) or not b.dry(e, n, half*1.42+1):
            return False
        if any(seg(q, a, d) < w-.4 for q in c for a, d, w in b.lines) or any(math.hypot(e-q['east'], n-q['north']) < half+3.2 for q in NODES):
            return False
        if any(max(abs(e-q['east']), abs(n-q['north'])) < half+5.5 for q in laid) or math.hypot(e, n) < 90:
            return False
        if math.hypot(e, n) < 125:
            return True
        return any(away(m, q) < 8 for q in c for h in near.get((int(e//20), int(n//20)), ()) for m in h)
    for i in range(-15, 18):
        for j in range(-12, 12):
            if wanted(i*24+6, j*24+6, 12):
                P('yardbig', i*24+6, j*24+6, 90*((i+j) % 2))
                done |= {(i*4+x, j*4+y) for x in range(4) for y in range(4)}
    for i in range(-30, 36):
        for j in range(-24, 24):
            e, n = i*12, j*12
            if (i*2, j*2) not in done and wanted(e, n, 6):
                P('yard', e, n, 90*((i+j) % 2))
                done |= {(i*2+x, j*2+y) for x in (0, 1) for y in (0, 1)}
    for i in range(-60, 72):
        for j in range(-48, 48):
            e, n = i*6-3, j*6-3
            if (i, j) not in done and wanted(e, n, 3):
                P('yardhalf', e, n, 90*(i % 2))


def kerbs():
    """Both edges of the streets, left out where streets meet and before a gate."""
    ways = [(a, c, r['width']/2, r) for r in roads for a, c in zip(r['points'], r['points'][1:])]
    gates = []
    for p in put:
        for d in solids(p['id'])[1]:
            if d['name'].split('.')[0] in ('bay', 'door') and abs(d['pos'][1]) < 1:
                f = math.radians(d['yaw'])
                gates += [world(p, d['pos'][0]+k*math.sin(f), d['pos'][2]+k*math.cos(f)) for k in ((2, 6, 10, 14, 18) if d['name'].startswith('bay') else (1.5,))]
    for r in roads:
        if r['width'] < 6 or r['points'][-1][2]:
            continue
        for s in (1, -1):
            run = 4.
            for a, c in zip(r['points'], r['points'][1:]):
                d = math.dist(a[:2], c[:2])
                u = ((c[0]-a[0])/d, (c[1]-a[1])/d)
                while run < d-2.5:
                    k = s*(r['width']/2+.1)
                    e, n = a[0]+u[0]*run+u[1]*k, a[1]+u[1]*run-u[0]*k
                    if not any(q is not r and seg((e, n), x, y) < w+2.2 for x, y, w, q in ways) and not any(math.dist((e, n), g) < 5 for g in gates) \
                            and not any(q is r and seg((e, n), x, y) < w-.3 for x, y, w, q in ways):
                        P('kerb', e, n, math.degrees(math.atan2(-u[1], u[0])))
                    run += 8.04
                run = max(2.5, run-d)


# ---- what is strewn: only where nothing else is ------------------------------------------------------

TALK = ('courier', 'porter', 'fitter', 'trader', 'runner', 'medic', 'planner', 'custodian', 'tech', 'stevedore', 'botanist', 'loader', 'bosun', 'sampler')


def crowd():
    """People who have met: in pairs, in the market, before the terminal, on the union's square, in the workers' street."""
    b, rng, k = Ground(), random.Random(9), 0
    for e0, e1, n0, n1, pairs in ((25.4, 31.4, 4, 30, 5), (-26, -14, -34, -4, 3), (8, 18, -8, 14, 2), (-226, -192, 58, 104, 3), (-3.4, 3.4, -238, -150, 3), (-28, 20, 100, 112, 1)):
        for _ in range(pairs):
            for _ in range(200):
                e, n, a = rng.uniform(e0, e1), rng.uniform(n0, n1), rng.uniform(0, 360)
                f = math.radians(a)
                spots = [(e, n, a), (e+1.15*math.sin(f), n+1.15*math.cos(f), a+180)]
                if all(b.open(x, y, .7, 0) for x, y, _ in spots) and all(math.dist((x, y), (p['east'], p['north'])) > 2 for x, y, _ in spots for p in people) \
                        and not any(seg((e, n), q, w) < 1.6 for q, w, _ in b.walks):
                    for x, y, t in spots:
                        who(TALK[k % len(TALK)], round(x, 2), round(y, 2), round(t) % 360)
                        k += 1
                    break


JOBS = dict(marshal='signal', controller='signal', yardmaster='signal', trader='shop', steward='shop', courier='deliver', porter='load',
            runner='deliver', stevedore='load', loader='load', handler='load', sorter='load', smelter='forge', caster='forge', breaker='repair', fitter='repair')


def jobs():
    """Where a round begins and ends there is something to do: at whatever stands nearest."""
    skip = ('brush', 'tree', 'planter', 'lamppost', 'seat', 'sign', *ROCK, *FLAT)
    stock = [p for p in put if p['id'][len(K):] not in skip]
    for p in people:
        if 'route' not in p:
            continue
        for q in p['route']:                                             # off the levelled ground they walk on what is there
            if len(q) > 2 and not inside(q[0], q[1], q[2]):
                q.pop()
        for i in (0, len(p['route'])-1):
            here, best = p['route'][i], None
            for o in stock:
                if math.hypot(o['east']-here[0], o['north']-here[1]) < reach(o['id'])+4:
                    for m, lo, hi in boxes(o):
                        d = away(m, here[:2])
                        if lo < p['height']+1.6 and hi > p['height']+.6 and d < 4 and (not best or d < best[0]):
                            best = (d, [sum(c[k] for c in m)/len(m) for k in (0, 1)])
            if best:
                kind = p['def'].split('.')[-1]
                p.setdefault('jobs', []).append(dict(stop=i, action=JOBS.get(kind, 'service'), face=best[1]))


def colours():
    """Banners on poles, three or more in sight of each way in: they change with the owner."""
    b = Ground()
    for e, n, yaw in ((-296, 11, 270), (-296, -11, 270), (-262, 10, 270), (-238, 10, 270),                    # the west road
                      (344, 12, 90), (344, -12, 90), (372, 11, 90), (238, 11, 90), (238, -11, 90),            # the bridge
                      (6, -246, 180), (-6, -246, 180), (5, -212, 180), (-5, -176, 180),                       # the south trail
                      (-233, 88, 90), (-233, 72, 90), (-14, 104, 0), (14, -104, 180), (-104, 14, 270), (104, -14, 90)):     # the union, the port
        h = 4 if 40 < n < 100 and e < -200 else 0
        spots = sorted(((x/2, y/2) for x in range(-16, 17) for y in range(-16, 17)), key=lambda q: math.hypot(*q))
        x, y = next((q for q in spots if b.dry(e+q[0], n+q[1], 1.2) and b.clear('banner', e+q[0], n+q[1], yaw, h, .5) and (h == 0 or inside(e+q[0], n+q[1], h))), (None, None))
        if x is None:
            print(f'no room for a banner by {e},{n}')
            continue
        b.add('banner', e+x, n+y, yaw, h)


def garrison():
    """Who defends it. A third of them stand where nobody sees them from outside; four keep the peace on the landing, the safe zone."""
    for kind, e, n, yaw, h in (
            ('guard', -278.6, 8.4, 270, 0), ('guard', -272, -8, 270, 0), ('gunner', -220, 15, 270, 9.4),
            ('guard', 364.6, -8.4, 90, 0), ('gunner', 341, 9.6, 90, .28),
            ('guard', 2.6, -238, 180, 0), ('guard', -2.6, -238, 180, 0), ('gunner', 15, -188, 180, 9.4),
            ('guard', -236, 82.6, 90, 4), ('guard', -236, 77.4, 90, 4), ('gunner', -241, 80, 90, 8.2),
            ('guard', -249, 73, 90, 4),
            ('guard', -19, -12.4, 60, 0), ('guard', 19, -12.4, 300, 0), ('guard', -36, -34, 270, .08), ('gunner', -19, 51, 120, 0)):
        people.append({'def': 'npc.league.'+kind, 'east': e, 'north': n, 'yaw': yaw, 'height': h})


# Where the hall's capture point is, and the store by it. Who joins or buys does it at the two counters of the terminal, in the
# safe zone (110 m round the landing), as in the other capitals: the hall is fought over.
MARKS = [dict(id='capture', east=-252, north=80, height=4), dict(id='recruit', east=-51.4, north=-29.4, height=.08, yaw=90), dict(id='store', east=-51.4, north=-38.6, height=.08, yaw=90),
         dict(id='counter', east=-173, north=73.2, height=0)]


def lamps():
    b = Ground()
    for r in roads:
        if r['width'] < 6 or r['points'][-1][2] < 0:
            continue
        pts, side, run = r['points'], 1, 10
        for a, c in zip(pts, pts[1:]):
            d = math.dist(a[:2], c[:2])
            while run < d:
                t = run/d
                for s in (side, -side):
                    k = s*(r['width']/2+1.3)
                    e, n = a[0]+(c[0]-a[0])*t+(c[1]-a[1])/d*k, a[1]+(c[1]-a[1])*t-(c[0]-a[0])/d*k
                    h = a[2]+(c[2]-a[2])*t
                    if b.clear('lamppost', e, n, 0, h, .5):
                        b.add('lamppost', e, n, round(math.degrees(math.atan2(c[0]-a[0], c[1]-a[1]))/15)*15, h)
                        break
                side, run = -side, run+26
            run -= d


def verges():
    """What lies along the ring road and wherever else the ground would be bare: walls of picked stone, stock, tracks."""
    b, rng = Ground(), random.Random(131)
    laid = [(p['east'], p['north'], dict(yard=6, yardbig=12, yardhalf=3, paving=6, path=2, pad=13)[p['id'][len(K):]]) for p in put if p['id'][len(K):] in ('yard', 'yardbig', 'yardhalf', 'paving', 'path', 'pad')]
    mine, few = [], []

    def bare(e, n, r):
        return not any(max(abs(e-x), abs(n-y)) < h+r for x, y, h in laid) and not any(math.hypot(e-x, n-y) < 11.5 for x, y in mine)

    def lay_(name, e, n, yaw):
        if not (inside(e, n, 0) and b.dry(e, n, 8) and b.clear(name, e, n, yaw, 0, .8)):
            return False
        b.add(name, e, n, yaw % 360, 0)
        mine.append((e, n))
        return True
    kinds, k = ('verge', 'vergestock', 'verge', 'verge', 'vergestock'), 0
    for r in (142.6, 151.5, 160.5):                              # rings round the ring road, broken where a street leaves
        for i in range(round(math.tau*r/13.6)):
            a = math.tau*i/round(math.tau*r/13.6)
            for d, t in ((0, 0), (1.5, 5), (-1, -5), (3, 20), (0, 90)):
                e, n = (r+d)*math.sin(a), (r+d)*math.cos(a)
                if bare(e, n, 1.5) and lay_(kinds[k % 5], e, n, math.degrees(a)+t+(180 if k % 2 else 0)):
                    k += 1
                    break
    for i in range(-27, 24):                                     # and the ground left over in the districts
        for j in range(-18, 18):
            e, n = i*13+rng.uniform(-2, 2), j*13+rng.uniform(-2, 2)
            if math.hypot(e, n) > 164 and k < 170 and bare(e, n, 2.5) and lay_(kinds[k % 5], e, n, rng.choice((0, 90, 180, 270))+rng.uniform(-8, 8)):
                k += 1
    spare = [(math.hypot(i*7, j*7), i*7+rng.uniform(-2, 2), j*7+rng.uniform(-2, 2)) for i in range(-48, 44) for j in range(-36, 36)]
    k, since = 0, len(put)
    for r, e, n in sorted(spare):                                # brush and stones where even that has no room, from the ring outward
        if 138 < r and k < 190 and bare(e, n, 1) and not any(math.hypot(e-x, n-y) < 6.5 for x, y in few) and inside(e, n, 0) and b.dry(e, n, 5):
            name, yaw = ('brush', 'boulders', 'brush')[k % 3], rng.uniform(0, 360)
            if b.clear(name, e, n, yaw, 0, .6):
                b.add(name, e, n, yaw, 0)
                few.append((e, n))
                k += 1
    loosen(since)


def green():
    """Trees by the water and the homes, brush and stock wherever a yard is left over."""
    b, rng, since = Ground(), random.Random(544), len(put)
    for (e0, e1, n0, n1, h), kinds, k in (
            ((-234, -110, 158, 178, 4), ('brush', 'tree', 'planter', 'seat', 'crates'), 16), ((-234, -110, 182, 202, 8), ('brush', 'tree', 'planter', 'seat', 'crates'), 16),
            ((-234, -110, 206, 226, 12), ('brush', 'tree', 'brush', 'planter', 'crates'), 16), ((-236, -108, 143, 153, 0), ('brush', 'crates', 'tree'), 8),
            ((-228, -140, 42, 120, 0), ('tree', 'brush', 'crates', 'planter', 'cart'), 26), ((-264, -234, 56, 104, 4), ('brush', 'tree', 'seat'), 10),
            ((-82, 62, 146, 240, 0), ('brush', 'crates', 'tree', 'beams', 'coils', 'cart', 'brush', 'freight'), 60),
            ((76, 186, 154, 240, 0), ('crates', 'brush', 'beams', 'coils', 'skip', 'cart', 'trailer', 'tree'), 34),
            ((138, 184, 14, 100, 0), ('crates', 'brush', 'skip', 'coils', 'tree', 'cart'), 24), ((186, 254, 104, 160, 0), ('crates', 'coils', 'skip', 'beams', 'brush'), 10),
            ((-268, -140, -34, -8, 0), ('brush', 'crates', 'tree', 'skip', 'trailer', 'freight'), 20), ((-328, -140, 8, 38, 0), ('brush', 'crates', 'tree', 'skip', 'trailer', 'freight'), 24),
            ((-296, -144, -150, -38, 0), ('beams', 'coils', 'crates', 'skip', 'brush', 'cart', 'scrap', 'freight'), 40),
            ((-198, -102, -170, -142, 0), ('brush', 'tree', 'brush', 'crates', 'planter'), 24), ((-226, -98, -254, -224, 0), ('brush', 'tree', 'brush', 'orepile'), 22),
            ((-58, 38, -258, -150, 0), ('brush', 'crates', 'tree', 'seat', 'cart', 'planter', 'skip'), 50),
            ((60, 146, -248, -134, 0), ('crates', 'scrap', 'skip', 'coils', 'beams', 'cart', 'brush'), 44),
            ((148, 236, -252, -94, 0), ('crates', 'coils', 'beams', 'skip', 'freight', 'cart', 'orepile'), 34),
            ((138, 246, -92, -10, 0), ('crates', 'brush', 'skip', 'trailer', 'coils', 'tree'), 26), ((338, 402, -34, 34, 0), ('brush', 'crates', 'tree', 'block3'), 14),
            ((-80, -58, -260, -142, 0), ('brush', 'tree', 'crates', 'skip'), 18), ((-292, -234, -262, -170, 0), ('orepile', 'spoil', 'brush', 'skip', 'cart'), 9),
            ((-122, 122, -122, 122, 0), ('planter', 'crates'), 0)):
        for i in range(k):
            for _ in range(12):
                name = kinds[i % len(kinds)]
                e, n, t = rng.uniform(e0, e1), rng.uniform(n0, n1), rng.choice((0, 90, 180, 270, rng.uniform(0, 360)))
                if b.dry(e, n, 5) and b.clear(name, e, n, t, h, 1.6):
                    b.add(name, e, n, t, h)
                    break
    loosen(since)


def folk():
    """People at work, and people under way."""
    for kind, e, n, yaw in (('trader', 22.7, 8, 90), ('trader', 22.7, 20.4, 90), ('trader', 33.9, 14.2, 270), ('steward', 22.7, 26.6, 90),
                            ('marshal', -46, 47, 90), ('handler', -18, 60, 90), ('loader', 16, 34, 270), ('bosun', 15.5, 62, 250)):
        who(kind, e, n, yaw)
    for kind, route in (
            ('courier', ((-20, 6), (-20, -20), (20, -20), (20, 6))), 
            ('porter', ((14, 46), (14, 74), (-15, 76))), ('runner', ((-28, 32), (-28, 4), (17, 4), (17, 30))), ('stevedore', ((28.3, 6), (28.3, 30))),
            ('smelter', ((54, 22), (54, 44))), ('trader', ((-28, 14), (-28, -14))),
            ('courier', ((-215, 64), (-215, 96))), ('steward', ((-187.4, 62), (-187.4, 78), (-187.4, 94))), ('botanist', ((-206, 98), (-190, 98))),
            ('fitter', ((86, 193), (170, 193))), ('millwright', ((170, 199), (84, 199))), ('tech', ((100, 192), (100, 199))),
            ('controller', ((230, 134), (244, 134))),
            ('caster', ((172, -172), (172, -146))), ('smelter', ((171, -158), (177.6, -158))), ('loader', ((159.6, -128), (159.6, -176))),
            ('belttech', ((164.6, 90), (164.6, 34))), ('belttech', ((164.4, -90), (164.4, -50))),
            ('rigger', ((-222, -84), (-222, -106))), ('millwright', ((-204, -68), (-204, -136))), ('breaker', ((74, -205.4), (108, -205.4))),
            ('sorter', ((112, -199), (140, -199))), ('sampler', ((-136, -173), (-136, -148))), ('surveyor', ((-242, -174), (-250, -200))),
            ('runner', ((-2.4, -140), (-2.4, -236))), ('custodian', ((2.4, -230), (2.4, -146))), ('medic', ((8, 173), (30, 173))),
            ('courier', ((-60, 176), (-30, 176))), 
            ('yardmaster', ((194, -43.5), (218, -43.5))), ('planner', ((-190, 7.4), (-250, 7.4))), ('porter', ((-240, -7.4), (-150, -7.4)))):
        a = route[0]
        who(kind, *a, round(math.degrees(math.atan2(route[1][0]-a[0], route[1][1]-a[1])) % 360), route)
    for kind, e, n, t, h in (('custodian', -170, 160.4, 90, 4), ('medic', -170, 184.6, 270, 8), ('steward', -190, 207.6, 90, 12), ('runner', -118, 161, 270, 4),
                             ('trader', -188, 148.2, 0, 0), ('trader', -174, 148.2, 0, 0), ('planner', -235, 85.4, 90, 4), ('marshal', -236, 70, 90, 4),
                             ('trader', -184.2, 60, 90, 0), ('trader', -184.2, 96, 90, 0), ('trader', 6.7, -172, 270, 0), ('trader', -6.8, -181, 90, 0),
                             ('orehand', 211, 35, 0, -26), ('controller', 208, -42.6, 0, 0), ('quarryman', -276, -206, 60, -6), ('quarryman', -296, -219, 200, -10),
                             ('rigger', 156.6, -146, 270, 0), ('breaker', 99.4, -215, 180, 0), ('caster', 176, -166, 90, 0)):
        who(kind, e, n, t, (), h)
    grades = [('node.ore.iron', 38.823, 144.889), ('node.ore.copper', 115.966, 115.966), ('node.sulfur', 171.935, 46.07), ('node.carbon', 144.889, -38.823),
              ('node.wreck', 115.966, -115.966), ('node.crystal', 46.07, -171.935), ('node.ore.iron', -38.823, -144.889), ('node.ore.copper', -115.966, -115.966),
              ('node.sulfur', -171.935, -46.07), ('node.carbon', -144.889, 38.823), ('node.wreck', -115.966, 115.966), ('node.crystal', -46.07, 171.935)]
    nodes.extend(dict(**{'def': d}, east=e, north=n, grade=3) for d, e, n in grades)


# ---- checking ----------------------------------------------------------------------------------------

CELL, W, D = .25, 460, 400                                  # a quarter of a metre; half the width and depth of the map
NX, NY = int(2*W/CELL), int(2*D/CELL)
_solids = {}


def solids(name):
    """The piece's solids as boxes: (corners of the footprint, low, high), and its points."""
    if name not in _solids:
        if not name.startswith(K):
            _solids[name] = ([([(-2, -2), (2, -2), (2, 2), (-2, 2)], 0, 3)], [])
        else:
            doc = json.loads((ROOT/f"art/structs/league_{name[len(K):]}.solids.json").read_text())
            out = []
            for s in doc['solids']:
                x, y, z, w = s['quat']
                m = [[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]]
                h = s['half']
                long = max(range(3), key=lambda c: abs(m[1][c])*h[c] if abs(m[1][c]) < .98 else 0)
                n = max(1, round(h[long]/1.5)) if .03 < abs(m[1][long]) < .98 else 1        # a slope in short lengths
                for i in range(n):
                    v = [[sum(m[r][c]*k[c]*h[c]*((2*i+1+k[c])/n-1)/k[c] if c == long else m[r][c]*k[c]*h[c] for c in range(3))+s['center'][r]
                          for r in range(3)] for k in ((a, b, c) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1))]
                    out.append((hull([(p[0], p[2]) for p in v]), min(p[1] for p in v), max(p[1] for p in v)))
            _solids[name] = (out, doc['points'])
    return _solids[name]


def hull(pts):
    pts = sorted(set((round(a, 4), round(b, 4)) for a, b in pts))

    def half(ps):
        out = []
        for p in ps:
            while len(out) > 1 and (out[-1][0]-out[-2][0])*(p[1]-out[-2][1])-(out[-1][1]-out[-2][1])*(p[0]-out[-2][0]) <= 1e-9:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(pts)+half(pts[::-1])


def world(p, x, z):
    s, c = math.sin(math.radians(p['yaw'])), math.cos(math.radians(p['yaw']))
    return p['east']+x*c+z*s, p['north']-x*s+z*c


_boxes = {}


def boxes(p):
    """The piece's solids where it stands: (footprint, low, high)."""
    key = (p['id'], p['east'], p['north'], p['yaw'], p['height'])
    if key not in _boxes:
        _boxes[key] = [([world(p, x, z) for x, z in poly], lo+p['height'], hi+p['height']) for poly, lo, hi in solids(p['id'])[0]]
    return _boxes[key]


def meet(a, b, slack=.05):
    """Two convex footprints overlap by more than slack."""
    for q in (a, b):
        for i, u in enumerate(q):
            v = q[(i+1) % len(q)]
            n = (v[1]-u[1], u[0]-v[0])
            k = math.hypot(*n)
            if k < 1e-6:
                continue
            pa, pb = [(p[0]*n[0]+p[1]*n[1])/k for p in a], [(p[0]*n[0]+p[1]*n[1])/k for p in b]
            if max(pa) < min(pb)+slack or max(pb) < min(pa)+slack:
                return False
    return True


def away(poly, p):
    """Metres from a point to a convex polygon, 0 in it."""
    best, inside = 1e9, True
    for i, a in enumerate(poly):
        b = poly[(i+1) % len(poly)]
        d = (b[0]-a[0], b[1]-a[1])
        l = d[0]*d[0]+d[1]*d[1]
        t = max(0, min(1, ((p[0]-a[0])*d[0]+(p[1]-a[1])*d[1])/l)) if l else 0
        best = min(best, math.hypot(p[0]-a[0]-d[0]*t, p[1]-a[1]-d[1]*t))
        inside &= d[0]*(p[1]-a[1])-d[1]*(p[0]-a[0]) >= -1e-9
    return 0 if inside else best


@functools.lru_cache(None)
def plot(name):
    """The rectangle a piece takes, as one box."""
    s = solids(name)[0]
    x, z = [q[0] for poly, _, _ in s for q in poly], [q[1] for poly, _, _ in s for q in poly]
    return [(min(x), min(z)), (max(x), min(z)), (max(x), max(z)), (min(x), max(z))]


_spans = {}


def spans(p):
    """boxes(p), each with its extent east and north."""
    key = (p['id'], p['east'], p['north'], p['yaw'], p['height'])
    if key not in _spans:
        _spans[key] = [(m, lo, hi, min(q[0] for q in m), max(q[0] for q in m), min(q[1] for q in m), max(q[1] for q in m)) for m, lo, hi in boxes(p)]
    return _spans[key]


def flat(p):
    return p['id'].startswith(K) and p['id'][len(K):] in FLAT


@functools.lru_cache(None)
def reach(name):
    return max(math.hypot(x, z) for poly, _, _ in solids(name)[0] for x, z in poly)


class Ground:
    """What stands where, for strewing."""

    def __init__(self):
        self.items = {}
        self.lines = [(a, b, r['width']/2) for r in roads for a, b in zip(r['points'], r['points'][1:])]+[EAST]
        self.walks = [(a, b, p['height']) for p in people for a, b in zip(p.get('route', [[p['east'], p['north']]]), p.get('route', [0, [p['east'], p['north']]])[1:])]
        for p in put:
            self.keep(p)

    def keep(self, p):
        if flat(p) and not p['id'].endswith('.rails'):
            return
        r = reach(p['id'])
        for i in range(int((p['east']-r)//20), int((p['east']+r)//20)+1):
            for j in range(int((p['north']-r)//20), int((p['north']+r)//20)+1):
                self.items.setdefault((i, j), []).append((p, r))

    def add(self, *a):
        P(*a)
        self.keep(put[-1])

    def dry(self, e, n, by):
        """Not in or near a pit, nor on the slope of one."""
        for c in cut:
            if 'polygon' in c:
                q = c['polygon']
                q = q if sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(q, q[1:]+q[:1])) > 0 else q[::-1]
                ins = False
                for a, b in zip(q, q[1:]+q[:1]):
                    if (a[1] > n) != (b[1] > n) and e < (b[0]-a[0])*(n-a[1])/(b[1]-a[1])+a[0]:
                        ins = not ins
                if ins or min(seg((e, n), a, b) for a, b in zip(q, q[1:]+q[:1])) < by-c['depth']/2.5:
                    return False
        return not any(seg((e, n), a, b) < 42+by for a, b in zip(RIFT, RIFT[1:]))

    def open(self, e, n, r, h):
        """Nothing stands within r of a point."""
        return not any(lo < h+3 and hi > h+.3 and x0-r < e < x1+r and y0-r < n < y1+r and away(m, (e, n)) < r
                       for p, q in self.items.get((int(e//20), int(n//20)), ()) for m, lo, hi, x0, x1, y0, y1 in spans(p))

    def clear(self, name, e, n, yaw, h, by):
        me = dict(id=K+name, east=e, north=n, yaw=yaw, height=h)
        r = reach(K+name)
        if any(math.hypot(e-q['east'], n-q['north']) < r+4 for q in NODES):
            return False
        if any(abs(z-h) < 2 and seg((e, n), a, b) < r+.6 for a, b, z in self.walks):
            return False
        tall = max(4, *(q[2] for q in solids(K+name)[0]))
        mine = list(boxes(me)) if len(solids(K+name)[0]) < 12 else [([world(me, *c) for c in plot(K+name)], h, h+tall)]
        w0, w1 = min(q[0] for m, _, _ in mine for q in m)-by, max(q[0] for m, _, _ in mine for q in m)+by
        v0, v1 = min(q[1] for m, _, _ in mine for q in m)-by, max(q[1] for m, _, _ in mine for q in m)+by
        edge = [(q[0]+(v[0]-q[0])*t, q[1]+(v[1]-q[1])*t) for m, _, _ in mine for q, v in zip(m, m[1:]+m[:1]) for t in ((0, .25, .5, .75) if r > 3 else (0,))]
        for a, c, w in self.lines:
            if seg((e, n), a, c) < w+r+1 and any(seg(q, a, c) < w+.5 for q in [(e, n), *edge]):
                return False
        for i in range(int((e-r-6)//20), int((e+r+6)//20)+1):
            for j in range(int((n-r-6)//20), int((n+r+6)//20)+1):
                for p, q in self.items.get((i, j), ()):
                    if math.hypot(e-p['east'], n-p['north']) > r+q+6:
                        continue
                    for d in solids(p['id'])[1]:                    # the space before its doors and bays
                        kind = d['name'].split('.')[0]
                        if kind in ('door', 'bay', 'capture', 'post', 'stock') and d['pos'][1] < 1:
                            f = math.radians(d['yaw'])
                            for k in ((1, 4) if kind == 'door' else (4, 9, 14, 18) if kind == 'bay' else (0,)):
                                x, z = world(p, d['pos'][0]+k*math.sin(f), d['pos'][2]+k*math.cos(f))
                                if math.hypot(x-e, z-n) < r+(1.2 if kind != 'bay' else 3):
                                    return False
                    for poly, lo, hi, x0, x1, y0, y1 in spans(p):
                        if lo > h+tall or hi < h-1 or x0 > w1 or x1 < w0 or y0 > v1 or y1 < v0:
                            continue
                        if any(min(away(poly, c) for c in m) < by or min(away(m, c) for c in poly) < by for m, _, _ in mine):
                            return False
        return True


def seg(p, a, b):
    d = (b[0]-a[0], b[1]-a[1])
    l = d[0]*d[0]+d[1]*d[1]
    t = max(0, min(1, ((p[0]-a[0])*d[0]+(p[1]-a[1])*d[1])/l)) if l else 0
    return math.hypot(p[0]-a[0]-d[0]*t, p[1]-a[1]-d[1]*t)


NODES = [dict(east=e, north=n) for e, n in ((38.8, 144.9), (116, 116), (171.9, 46.1), (144.9, -38.8), (116, -116), (46.1, -171.9),
                                                  (-38.8, -144.9), (-116, -116), (-171.9, -46.1), (-144.9, 38.8), (-116, 116), (-46.1, 171.9))]
JOINED = {frozenset(q) for q in (('belt', 'transfer'), ('beltspan', 'belt'), ('beltrise', 'belt'), ('beltrise', 'orepile'), ('beltspan', 'beltspan'), ('belt', 'belt'), ('belt', 'stove'), ('transfer', 'foundry'),
                                 ('retain', 'retain'), ('retain', 'steps'), ('retain', 'retainend'), ('steps', 'steps'), ('arcade', 'arcade'), ('basin', 'basin'), ('rails', 'cart'),
                                 ('orepile', 'hopper'), ('guard', 'guard'), ('belt', 'shop'), ('rails', 'adit'), ('steps', 'planter'))}


def check(doc):
    bad = []
    items = doc['put']
    short = lambda p: p['id'].replace(K, '')
    label = lambda p: f"{short(p)} at {p['east']:g},{p['north']:g}"
    shapes = [list(boxes(p)) for p in items]
    # Overlaps.
    grid = {}
    for i, p in enumerate(items):
        if flat(p):
            continue
        r = reach(p['id'])
        for a in range(int((p['east']-r)//16), int((p['east']+r)//16)+1):
            for b in range(int((p['north']-r)//16), int((p['north']+r)//16)+1):
                grid.setdefault((a, b), []).append(i)
    seen = set()
    for cell in grid.values():
        for x in range(len(cell)):
            for y in range(x):
                i, j = cell[y], cell[x]
                if (i, j) in seen:
                    continue
                seen.add((i, j))
                if frozenset((short(items[i]), short(items[j]))) in JOINED or (short(items[i]) in ROCK and short(items[j]) in ROCK):
                    continue
                if any(lo < h2-.05 and l2 < hi-.05 and meet(a, b) for a, lo, hi in shapes[i] for b, l2, h2 in shapes[j]):
                    bad.append(f'{label(items[i])} overlaps {label(items[j])}')
    for p, s in zip(items, shapes):
        for q in doc['nodes']:
            if not flat(p) and any(lo < p['height']+3 and away(a, (q['east'], q['north'])) < 2.5 for a, lo, _ in s):
                bad.append(f"{label(p)} stands on {q['def']}")
    # What stands in a person's way, and in a truck's, on a grid of a quarter of a metre.
    ground = {round(p['height'], 1) for p in items}
    foot, lorry = [0]*NY, [0]*NY
    for p, s in zip(items, shapes):
        for a, lo, hi in s:
            for rows, z0, z1 in ((foot, .35, 1.8), (lorry, .4, 4.4)):
                if lo < p['height']+z1 and hi > p['height']+z0:
                    fill(rows, a)
    # Before every door.
    for p in items:
        for d in solids(p['id'])[1]:
            if d['name'].split('.')[0] != 'door' or abs(d['pos'][1]) > .5:
                continue
            f = math.radians(d['yaw'])
            for k in (.6, 1.6, 2.4):
                e, n = world(p, d['pos'][0]+k*math.sin(f), d['pos'][2]+k*math.cos(f))
                if not free(foot, e, n, .6):
                    bad.append(f"{d['name']} of {label(p)} is blocked at {e:.1f},{n:.1f}")
                    break
    # Roads.
    for r in doc['roads']:
        half = r['width']/2-.4
        for a, b in zip(r['points'], r['points'][1:]):
            d = math.dist(a[:2], b[:2])
            for i in range(int(d/2)+1):
                e, n = a[0]+(b[0]-a[0])*i*2/d, a[1]+(b[1]-a[1])*i*2/d
                rows = lorry if r['width'] > 5 else foot
                k = [k for k in (-half, -half/2, 0, half/2, half) if not free(rows, e+(b[1]-a[1])/d*k, n-(b[0]-a[0])/d*k, .3)]
                if k:
                    bad.append(f'the road of {r["width"]:g} m is blocked at {e:.0f},{n:.0f}')
    # Trucks: open ground is where a road is, or a yard before a bay.
    goals = []
    for p in items:
        for d in solids(p['id'])[1]:
            if d['name'].split('.')[0] == 'bay':
                e, n = world(p, d['pos'][0], d['pos'][2])
                goals.append((f"{d['name']} of {label(p)}", e, n, d['yaw']+p['yaw'], p['height']))
    goals += [(f'the halt at {e:g},{n:g}', e, n, t, 0) for e, n, t in stops]
    pits = [0]*NY
    for c in doc['cut']:
        if 'polygon' in c:
            q = c['polygon']
            mid = [sum(p[k] for p in q)/len(q) for k in (0, 1)]
            grow = -c['depth']/2.5
            fill(pits, [(p[0]+(p[0]-mid[0])/math.dist(p, mid)*grow, p[1]+(p[1]-mid[1])/math.dist(p, mid)*grow) for p in q])
        else:
            for a, b in zip(c['points'], c['points'][1:]):
                fill(pits, band(a, b, 42))
    fill(pits, [(236, -13), (352, -13), (352, 13), (236, 13)], True)              # the viaduct
    walls = [a | b for a, b in zip(lorry, pits)]
    for r in doc['roads']:
        if any(p[2] < 0 for p in r['points']):                                     # into the quarry
            for a, b in zip(r['points'], r['points'][1:]):
                fill(walls, band(a, b, r['width']/2+3), True)
            fill(walls, [(-285, -215), (-255, -215), (-255, -190), (-285, -190)], True)
            for k in range(NY):
                walls[k] |= lorry[k]
    for name, e, n, yaw, h in goals:
        if h == 0 and not drive(walls, e, n, yaw):
            bad.append(f'no truck gets to {name} ({e:.0f},{n:.0f})')
    # People.
    for p in doc['people']:
        for a, b in zip([[p['east'], p['north']], *p.get('route', [])], p.get('route', []) or [[p['east'], p['north']]]):
            d = math.dist(a, b)
            for i in range(int(d)+1):
                e, n = a[0]+(b[0]-a[0])*i/max(d, 1), a[1]+(b[1]-a[1])*i/max(d, 1)
                if not free(foot, e, n, .35):
                    bad.append(f"{p['def']} at {p['east']:g},{p['north']:g} is stopped at {e:.0f},{n:.0f}")
                    break
            else:
                continue
            break
    print(f"L0: {len(items)} pieces of {len({p['id'] for p in items})} kinds, {len(doc['people'])} people, {len(goals)} bays and halts, {len(bad)} problem(s)")
    for b in dict.fromkeys(bad):
        print('  '+b)
    return not bad


def band(a, b, half):
    d = math.dist(a[:2], b[:2])
    u = ((b[0]-a[0])/d, (b[1]-a[1])/d)
    a, b = (a[0]-u[0], a[1]-u[1]), (b[0]+u[0], b[1]+u[1])
    return [(p[0]+u[1]*k, p[1]-u[0]*k) for p, k in ((a, half), (b, half), (b, -half), (a, -half))]


def fill(rows, poly, off=False):
    """The cells whose middle is in the convex polygon."""
    lo, hi = min(p[1] for p in poly), max(p[1] for p in poly)
    for j in range(max(0, int((lo+D)/CELL)), min(NY-1, int((hi+D)/CELL))+1):
        y = max(lo+1e-6, min(hi-1e-6, -D+(j+.5)*CELL))
        xs = [a[0]+(b[0]-a[0])*(y-a[1])/(b[1]-a[1]) for a, b in zip(poly, poly[1:]+poly[:1]) if (a[1] > y) != (b[1] > y)]
        if len(xs) < 2:
            continue
        i, k = max(0, int((min(xs)+W)/CELL)), min(NX-1, int((max(xs)+W)/CELL))
        m = ((1 << (k-i+1))-1) << i
        rows[j] = rows[j] & ~m if off else rows[j] | m


def free(rows, e, n, r):
    i, j = round((e+W-r)/CELL), round((n+D-r)/CELL)
    k = max(1, round(2*r/CELL))
    m = ((1 << k)-1) << i
    return not any(rows[y] & m for y in range(j, j+k))


TURNS = 32
LONG, WIDE, RADIUS = 8, 2.8, 10.
_masks = []


def masks():
    """For each heading the rows of cells a truck covers, with a hand's breadth around it."""
    if not _masks:
        for t in range(TURNS):
            a = math.tau*t/TURNS
            f, s = (math.sin(a), math.cos(a)), (math.cos(a), -math.sin(a))
            out = []
            for dy in range(-18, 19):
                bits = 0
                for dx in range(-18, 19):
                    x, y = dx*CELL, dy*CELL
                    if abs(x*f[0]+y*f[1]) <= LONG/2+.1 and abs(x*s[0]+y*s[1]) <= WIDE/2+.1:
                        bits |= 1 << (dx+18)
                if bits:
                    out.append((dy, bits))
            _masks.append(out)
    return _masks


def fits(rows, e, n, t):
    i, j = int((e+W)/CELL)-18, int((n+D)/CELL)
    return not any(rows[j+dy] >> i & bits for dy, bits in masks()[t % TURNS])


def drive(rows, e, n, yaw):
    """Can a truck come from the main road into this place, nose in or nose out?"""
    turn = math.tau/TURNS
    step = RADIUS*turn
    begin = (142., -2.) if e > 0 else (-142., -2.)
    start = [(*begin, t) for t in ((TURNS//4, 3*TURNS//4))]
    goal = round(yaw/360*TURNS) % TURNS
    if not (fits(rows, e, n, goal)):
        return False
    heap, best = [], {}
    # From the bay outwards: it is the tight end.
    for t in {goal}:
        heapq.heappush(heap, (math.dist((e, n), begin), 0., e, n, t))
    while heap:
        _, cost, x, y, t = heapq.heappop(heap)
        if math.dist((x, y), begin) < 9:
            return True
        key = (round(x), round(y), t % TURNS)
        if key in best:
            continue
        best[key] = cost
        if len(best) > 250000:
            return False
        a = t*turn
        for way in (1, -1):
            for bend in (0, 1, -1):
                b = a+bend*turn*way*.5
                u, v = x+way*step*math.sin(b), y+way*step*math.cos(b)
                q = (t+bend*way) % TURNS
                if (round(u), round(v), q) in best or not fits(rows, u, v, q):
                    continue
                c = cost+step*(1 if way > 0 else 1.6)
                heapq.heappush(heap, (c+math.dist((u, v), begin), c, u, v, q))
    return False


# ---- the file ----------------------------------------------------------------------------------------

def tidy(v):
    """Short numbers. A height is always written, 0 too: a piece without one stands on the ground."""
    if isinstance(v, float):
        v = round(v, 2)
        return int(v) if v == int(v) else v
    if isinstance(v, dict):
        return {k: tidy(q) for k, q in v.items() if not (k == 'yaw' and q == 0 or k == 'loose' or k == 'height' and v.get('loose'))}
    return [tidy(q) for q in v] if isinstance(v, (list, tuple)) else v


def write():
    lay()
    doc = dict(level=level, cut=cut, roads=roads, put=put, marks=MARKS, people=people, nodes=nodes)
    lines = [f'  {json.dumps(k)}: {json.dumps(v)}' for k, v in (('gates', [[-370, 35.6, 300], [240, 0, 90]]),        # for layout.py
                                                             ('join', sorted(sorted(q)*(2 if len(q) == 1 else 1) for q in JOINED | {frozenset((a, b)) for a in ROCK for b in ROCK})))]
    lines += [f'  {json.dumps(k)}: [\n    '+',\n    '.join(json.dumps(tidy(r), separators=(',', ':')) for r in v)+'\n  ]' for k, v in doc.items()]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text('{\n'+',\n'.join(lines)+'\n}\n')
    edges()


def edges():
    """Where the slabs end: gravel, kerbs and rims, by the rule all of the League's places have (edges.mjs), on the ground as it is.
    And last the stillages that show its store (yards.mjs)."""
    with tempfile.TemporaryDirectory(dir=ROOT) as d:
        for args in (('heights.mjs', 'L0', f'{d}/g'), ('edges.mjs', 'L0', f'--ground={d}/g.h', '--most=3370'), ('yards.mjs', 'L0', f'--ground={d}/g.h')):
            subprocess.run(['node', ROOT/'art/tools/sites'/args[0], *args[1:]], check=True, cwd=ROOT)


if __name__ == '__main__':
    if '--check' not in sys.argv:
        write()
    else:
        quarry()
        lifts()
        foundry()                                           # only their halts
    d = json.loads(OUT.read_text())
    for row_ in d['people']:
        row_['route'] = [q[:2] for q in row_.get('route', [])]
    for part in ('put', 'people', 'level'):
        for row_ in d[part]:
            row_.setdefault('yaw', 0)
            row_.setdefault('height', 0)
    sys.exit(0 if check(d) else 1)
