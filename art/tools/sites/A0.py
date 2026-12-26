"""Lays out Rainwell (A0), the Assembly's capital: server/data/frontier/sites/A0.json.

    python3 art/tools/sites/A0.py && python3 art/tools/sites/layout.py A0

After docs/visual/frontier/capitals (A0-plan, districts.json "A"): the live landing in the middle,
nine parcels round a loop road, each on its own height, homes in the woods between them, the intake
bridge over the river in the west. Metres east and north of the node, heights over the node.
"""
import json
import math
import random

from layout import ROOT, Site, Grid, piece, place, spans, upright, write, zone_things

rng = random.Random(545)
A = 'struct.assembly.'
level, cut, roads, put, people = [], [], [], [], []


def pad(e, n, w, d, h, yaw=0):
    level.append(dict(east=e, north=n, width=w, depth=d, height=h, **({'yaw': yaw} if yaw else {})))


def road(kind, width, *pts):
    roads.append(dict(kind=kind, width=width, points=[[round(v, 2) for v in p] for p in pts]))
    return pts


def add(id, e, n, yaw=0, h=None):
    p = dict(id=id if id.startswith('struct') else A+id, east=round(e, 2), north=round(n, 2), yaw=round(yaw % 360, 1))
    if h is not None:
        p['height'] = round(h, 2)
    put.append(p)
    return p


def ring(r, bearing):
    """A place r metres out at a bearing from north."""
    a = math.radians(bearing)
    return r*math.sin(a), r*math.cos(a)


def hill(e, n):
    """How the land between the parcels goes down towards the edge of the plateau."""
    k = max(0, min(1, (math.hypot(e, n)-215)/125))
    return round(-5*k*k*(3-2*k), 1)


def table(rows, x):
    for (a, p), (b, q) in zip(rows, rows[1:]):
        if a <= x <= b:
            return p+(q-p)*(x-a)/(b-a)
    return rows[0][1] if x < rows[0][0] else rows[-1][1]


def edge(n):
    """How far east the plateau goes: behind it a river of the planet runs 35 m down."""
    return table([(-334, 272), (-200, 304), (0, 292), (100, 290), (200, 268), (334, 236)], n)


# ---- the river, its bridge and the falls ----------------------------------------------------------
# The bank of the plan, 76 m wide, 15 m deep, with 4 m of water: a hill closes it at both ends.
middle = [(-292, 292), (-267, 221), (-301, 118), (-283, 67), (-298, -71), (-273, -139), (-298, -226), (-252, -334)]
WIDE, WATER = 38, -11.
bank = [(e+WIDE, n) for e, n in middle]
cut.append(dict(polygon=[[e+WIDE, n] for e, n in middle]+[[-240, -372], [-268, -372]]+[[e-WIDE, n] for e, n in reversed(middle)]+[[-312, 316], [-270, 318]],
                depth=-15, water=WATER))
add('bridge', -290, 0, 180, 0)
add('checkpoint', -364, 0, 90, 0)
EAST = math.degrees(math.atan2(110, 33))         # the road to Spore, over the planet's own river
add('bridge_tall', 348, 26.7, EAST+90, -.5)               # it falls to the east as the generator's road does, a metre in all
add('checkpoint', 279, 5.6, 72, 0)


def east_bank(n):
    n = max(-334, min(292, n))
    for (e0, n0), (e1, n1) in zip(bank, bank[1:]):
        if n1 <= n <= n0:
            return e0+(e1-e0)*(n0-n)/(n0-n1)


# ---- roads ---------------------------------------------------------------------------------------
road('road', 13, (-410, 0, 0), (-344, 0, 0), (-236, 0, 0), (-131, 0, 0))
road('road', 13, (131, 0, 0), (263, 0, 0), (299, 12, 0), (400, 42.3, -.4), (430, 51.3, -2.6))
LOOP = road('road', 13, *[(*ring(131, 11.25*i), 0) for i in range(33)])
for s in (1, -1):
    road('trail', 3.2, (0, 330*s, -.2), (4*s, 280*s, -.2), (-3, 230*s, 0), (3, 180*s, 0), (0, 131*s, 0), (0, 104*s, 0))
station_road = road('lane', 8, (*ring(131, 294), 0), (-146, 71, .8), (-172, 92, 2.4), (-182, 103, 3))
tunnel_road = road('lane', 11, (*ring(131, 327), 0), (-80, 134, 1), (-94, 158, 2.2), (-120, 158, 4), (-146, 158, 6), (-172, 158, 8), (-186, 158, 8))
archive_road = road('lane', 8, (*ring(131, 25), 0), (64, 142, 1.8), (76, 166, 3.8), (86, 184, 5))
survey_road = road('lane', 8, (*ring(131, 66), 0), (140, 62, 2), (160, 80, 4.6), (176, 96, 7), (186, 104, 8))
homes_road = road('lane', 6, (222, 0, 0), (222, -18, 1.4), (222, -33, 3))
nursery_road = road('lane', 8, (*ring(131, 127), 0), (130, -106, 1), (141, -130, 2.4), (142.5, -148, 3))
loop_road = road('lane', 8, (*ring(131, 158), 0), (61, -160, .8), (64, -194, 1.8), (64, -206, 2))
filter_road = road('lane', 6, (*ring(131, 214), 0), (-84, -140, 0), (-92, -161, 0))
pump_road = road('lane', 8, (*ring(131, 244), 0), (-150, -72, .8), (-172, -82, 1.8), (-186, -84, 2))
H = lambda *p: [(e, n, hill(e, n)) for e, n in p]
north_east = road('path', 2.6, *H((-1, 236), (26, 246), (58, 262), (108, 256), (156, 240), (196, 205), (244, 184), (268, 144), (272, 92), (262, 34)), (262, 8, 0))
north_west = road('path', 2.6, *H((0, 246), (-36, 250), (-96, 252), (-160, 250), (-196, 232), (-201, 196)), (-204, 150, 3))
south_east = road('path', 2.6, *H((2, -296), (50, -306), (110, -302), (152, -268), (206, -236), (250, -206), (284, -160)), (288.6, -122, 3), (283, -101, 6.4))
south_west = road('path', 2.6, *H((-2, -232), (-46, -244), (-96, -248), (-150, -246), (-200, -226)), (-226, -178, 0), (-228, -140, 2))
bank_walk = road('path', 2.6, (-236, -16, 0), (-240, -30, .6), (-236, -44, 1.6), (-236, -50, 2))

# ---- the square: what the live landing has, in the Assembly's own forms ---------------------------
for i, (e, n) in enumerate(((46, 46), (46, -46), (-46, -46), (-46, 46))):
    add('square', e, n, 90*i, 0)
for n in (31, 61, 91):
    add('pad', 0, n, 0, .06)
add('pad', -34, 60, 0, .06)
add('tower', 0, -46, 0, 0)
add('planter', 0, -27, 0, .06)
for i, x in enumerate((-13, -6.5, 0, 6.5, 13)):
    add('stall', x, -16.4, 0, .06)
for q in (0, 90, 180, 270):
    for k in (28, 62):
        add('arcade', *ring(99.5, q+k), q+k+180, 0)
add('terminal', 55, 36, 270, 0)
add('glasshouse', -46, -34, 90, .06)
for e, n, t in ((40, -40, 20), (56, -30, 65), (-46, 10, 100)):
    add('canopy', e, n, t, .06)
for e, n, t in ((34, -26, 25), (44, -14, 270), (-42, -10, 80), (-33, 4, 60), (-56, 24, 110)):
    add('stall', e, n, t, .06)
add('gate', 0, 116, 0, 0)
add('gate', 0, -100, 0, 0)
add('gate', 99, 0, 90, 0)
add('gate', -99, 0, 90, 0)
for e, n in ((-20, 45), (20, 45), (-16.5, 74), (16.5, 74), (-24, -24), (24, -24), (-24, -60), (24, -60), (-16, 14), (16, 14)):
    add('lamp', e, n, math.degrees(math.atan2(-e, -n)), .06)
for b in range(0, 360, 15):
    e, n = ring(87, b+7.5)
    add('lamp', e, n, b+187.5, .06)
for b in (100, 118, 136, 154, 172, 188, 206, 224, 242, 260, 284):
    e, n = ring(72, b)
    add('planter', e, n, 0, .06)
    add('maple', e, n, b*7, .7)
for b in (94, 109, 127, 145, 163, 197, 215, 233, 251, 266, 292):
    e, n = ring(72, b)
    add('bench', e, n, b, .06)
for b in (22, 36, 102, 116, 130, 144, 158, 172, 188, 202, 216, 230, 244, 258, 284, 298, 312, 326, 340):
    add('island', *ring(80, b), b+180, .06)
    for k in (-5, 0, 5):
        add('maple', *ring(80, b+k*.72), b*7+k*20, .45) if (b+k) % 3 and math.dist(ring(80, b+k*.72), (-34, 60)) > 16 else None  # the shuttle's port stays clear
for e, n in ((-14, -33), (14, -33), (-15.5, -46), (15.5, -46), (-14, -59), (14, -59)):
    add('bed', e, n, 90, .06)
for e, n, t in ((23, 61, 10), (24, 57, -20), (-19, 57, 80), (-18, 66, 100), (35, 16, 30), (-52, 71, 60)):
    add('cart', e, n, t, .06)
for e, n, t in ((26, 64, 0), (-19, 51, 90), (33, -18, 20)):
    add('struct.common.pallet', e, n, t, .06)
for e, n, t in ((-9.5, 45, 0), (9.5, -86, 180), (76, 9.5, 90), (-76, -9.5, 270)):
    add('sign', e, n, t, .06)

# ---- 1 field station -----------------------------------------------------------------------------
pad(-208, 96, 62, 84, 3)
add('station', -217, 104, 90, 3)
add('home_d', -212, 65.5, 90, 3)
add('tank_ball', -189, 60, 0, 3)
add('tank', -189, 72, 90, 3)
add('pipe_run', -196.5, 66, 0, 3)
for e, n, t in ((-184, 86, 0), (-184, 118, 0)):
    add('low_wall', e, n, 90+t, 3)
add('cart', -190, 122, 30, 3)
add('struct.common.pallet', -193, 124, 10, 3)

# ---- 2 glass tunnels, each two metres over the next ------------------------------------------------
for i in range(4):
    e, h = -94-26*i, 2+2*i
    pad(e, 199, 20.6, 69, h)
    add('tunnel', e, 203, 180, h)
    for n in (180, 192, 204, 216, 228):
        if i:
            add('low_wall', e+11.4, n, 90, h-.9)
    add('bed', e-8, 168.6, 0, h)
    add('lamp', e+9, 166.5, 180, h)
add('tank_ball', -190.5, 171, 0, 8)
pad(-190.5, 168, 13, 22, 8)

# ---- 3 seed archive ------------------------------------------------------------------------------
pad(103, 205, 100, 64, 5)
add('archive', 104, 214, 180, 5)
add('home_d', 143, 206, 270, 5)
add('tank', 64, 224, 180, 5)
add('tank', 64, 212.6, 180, 5)
add('glasshouse', 122, 183, 90, 5)
for e, n in ((103.5, 190), (100.5, 184)):
    add('bed', e, n, 90, 5)
for e, n in ((68, 190), (96, 176), (134, 192)):
    add('lamp', e, n, 180, 5)

# ---- 4 observatories -----------------------------------------------------------------------------
pad(210, 117, 74, 74, 8, 61)
T = 241
add('observatory', 210, 117, T, 8)
for k in (1, -1):
    e, n = place(210, 117, T, 50.8*k, 0)
    pad(e, n, 32, 32, 8, 61)
    add('observatory_s', e, n, T, 8)
    add('skybridge', *place(210, 117, T, 30.4*k, 0), T, 8)
for x, z in ((9, 27), (-9, 27), (24, 22), (-24, 22)):
    add('lamp', *place(210, 117, T, x, z), T, 8)
for x, z in ((14, 26), (-14, 26)):
    add('planter', *place(210, 117, T, x, z), 0, 8)
    add('maple', *place(210, 117, T, x, z), x*9, 8.65)

# ---- 5 canopy homes: two terraces ------------------------------------------------------------------
pad(239, -45, 98, 27, 3)
pad(239, -84, 98, 34, 7)
for i in range(8):
    add('steps' if i in (2, 5) else 'terrace', 197+12*i, -59.2, 0, 3)
add('home_c', 199, -47, 10, 3)
add('home_a', 239, -48.5, 0, 3)
add('home_d', 268, -46.5, 0, 3)
add('home_c', 283, -44, 340, 3) if False else None
add('home_a', 208, -83, 180, 7)
add('home_b', 247, -84, 0, 7)
add('home_c', 277, -80, 330, 7)
for e, n, h in ((212, -36, 3), (232, -35, 3), (254, -36, 3), (196, -69, 7), (233, -69, 7), (262, -69, 7)):
    add('lamp', e, n, 0 if h == 3 else 0, h)
for e in (216, 226, 250):
    add('bench', e, -57.2, 0, 3)

# ---- 6 nursery -----------------------------------------------------------------------------------
pad(148, -171, 98, 55, 3)
add('nursery', 126, -172, 0, 3)
for e in (160, 173, 186):
    add('glasshouse', e, -186, 0, 3)
    add('glasshouse', e, -164, 0, 3)
    for k in (-2.4, 2.4):
        add('bed', e+k, -175, 0, 3)
add('tank', 192, -150.5, 270, 3)
add('home_d', 164, -149.5, 0, 3)
for e, n in ((151, -156), (151, -172), (151, -188)):
    add('lamp', e, n, 270, 3)

# ---- 7 loop aqueduct: two lines of rings -----------------------------------------------------------
pad(75, -250, 116, 74, 2)
for n, k in ((-232, 1), (-268, -1)):
    for i in range(3):
        add('aqueduct', 76+24*(i-1), n, 90*k, 2)
    add('aqueduct_head', 76+44*k, n, 90*k, 2)
    add('tank', 76-41.4*k, n, 0, 2)
add('struct.common.crates', 74, -209.4, 5, 2)
add('cart', 55, -210, 80, 2)
for e in (52, 88):
    add('lamp', e, -215, 0, 2)
    add('lamp', e, -250, 0, 2)

# ---- 8 filter gardens: basins below, reed beds above ------------------------------------------------
pad(-138, -178, 115, 34, 0)
pad(-138, -216, 115, 31, 4)
for i in range(9):
    add('cascade' if i in (2, 6) else 'steps' if i == 4 else 'terrace', -186+12*i, -194, 0, 0)
for i in range(4):
    add('basin', -177+26*i, -180.4, 0, 0)
    add('lamp', -164+26*i, -169, 0, 0) if i < 3 else None
add('pool', -172, -213, 8, 4)
add('pool', -104, -213, 188, 4)
add('glasshouse', -138, -211.5, 0, 4)
add('home_d', -138, -226, 0, 4) if False else None
for e, n, t in ((-172, -226, 0), (-160, -226, 0), (-116, -226, 0), (-104, -226, 0), (-150, -206, 90), (-126, -206, 90)):
    add('bed', e, n, t, 4)
for e in (-188, -154, -122, -88):
    add('lamp', e, -203.4, 0, 4)

# ---- 9 pump hall ---------------------------------------------------------------------------------
pad(-214, -91, 62, 92, 2)
add('pumphall', -212, -84, 90, 2)
for e in (-231, -219):
    add('tank', e, -115, 180, 2)
add('tank_ball', -204, -116, 270, 2)
for e, n in ((-230, -59), (-221, -59), (-212, -59)):
    add('pipe_run', e, n, 0, 2)
add('home_c', -196, -55, 90, 2)
add('struct.common.crates', -187, -64, 10, 2)
for e, n in ((-187, -70), (-187, -98), (-196, -126)):
    add('lamp', e, n, 270, 2)

# ---- the ring aqueduct from the falls over the river -------------------------------------------------
for i in range(7):
    e = -325+24*i
    add('aqueduct_river' if i < 4 else 'aqueduct', e, 34, 90, 0)
add('aqueduct_head', -161, 34, 90, 0)
add('aqueduct_head', -345, 34, 270, 0)

# ---- the banks: rock, falls, and a rail where one walks ----------------------------------------------
for n in range(292, -332, -8):
    if -20 < n < 50:
        continue
    e = east_bank(n)
    (a, b) = (east_bank(min(292, n+3)), east_bank(max(-333, n-3)))
    out = 270+math.degrees(math.atan2(b-a, 6))
    if n in (100, 132, 212, 284) or n in (-108, -188):
        add('falls', e-.5, n, out, hill(e, n))
    else:
        add('crag', e-1+rng.uniform(-1, .6), n+rng.uniform(-1.5, 1.5), out+rng.uniform(-14, 14), hill(e, n)-rng.uniform(0, 1.4))
    w = e-2*WIDE
    if n not in (33, 44):
        low = table([(-334, -10), (-200, -8.6), (-100, -3), (-40, -.4), (60, -1), (100, -4), (200, -8.6), (334, -10)], n)
        add('crag', w+1+rng.uniform(-.6, 1), n+rng.uniform(-1.5, 1.5), out+180+rng.uniform(-14, 14), low-rng.uniform(0, 1.4))
for e, n, h in ((-290, 318.5, 3), (-286.5, 325, 15.6)):       # off the hill at its head, in two steps
    add('falls', e, n, 180, h)
for e, n, h in ((-303.5, 318, 1), (-276, 318, 2), (-299, 325, 12.4), (-273.5, 325, 11)):
    add('crag', e, n, 180+rng.uniform(-14, 14), h)
add('falls', -254, -370.5, 0, 3)                    # and off the hill at its foot; it goes out by the pump halls and the aqueduct
for e, h in (-240.5, 1.4), (-267.5, 1):
    add('crag', e, -371, rng.uniform(-14, 14), h)

# ---- homes in the woods -----------------------------------------------------------------------------
HOMES = [('home_e', 29, 223, 190), ('home_e', -38, 228, 165), ('home_b', 62, 284, 180), ('home_d', 112, 275, 178), ('home_a', 164, 262, 200),
         ('home_b', 212, 228, 216), ('home_c', 252, 204, 215), ('home_c', 285, 118, 262), ('home_c', 285, 68, 268), ('home_c', 254, 34, 215),
         ('home_d', -70, 270, 180), ('home_a', -107, 270, 176), ('home_e', -150, 273, 170), ('home_c', -194, 264, 150), ('home_c', -28, 268, 190), ('home_c', 24, 268, 170),
         ('home_b', 86, -324, 0), ('home_c', 128, -322, 350), ('home_a', 178, -284, 330), ('home_e', 172, -230, 170), ('home_b', 238, -240, 320),
         ('home_c', 236, -188, 135), ('home_d', 270, -218, 310), ('home_c', 272, -160, 282), ('home_e', 165, -84, 300),
         ('home_a', -46, -266, 0), ('home_e', -46, -222, 190), ('home_b', -104, -274, 0), ('home_d', -148, -266, 0), ('home_c', -184, -256, 20), ('home_a', -222, -246, 50),
         ('home_c', 34, 186, 230), ('home_c', -46, 196, 120), ('home_e', 201, 31, 180), ('home_d', 176, -30, 0),
         ('home_c', -24, 160, 150), ('home_d', -172, -22, 0), ('home_e', -38, -178, 10), ('home_c', 24, -168, 340), ('home_e', -150, 123, 100), ('home_c', 114, 150, 200), ('home_c', 142, 104, 235)]
for id, e, n, t in HOMES:
    w, d = dict(home_a=(34, 19), home_b=(39, 23), home_c=(14, 14), home_d=(25, 13), home_e=(42, 22))[id]
    h = hill(e, n)
    pad(e, n, w, d, h, t)
    add(id, e, n, t, h)

# ---- the land between: flat steps that follow the roads and the yards ----------------------------------
def land(e, n):
    up, all_ = hill(e, n)/25**3, 1/25**3
    for l in level[:PARCELS]:
        s, c = math.sin(math.radians(l.get('yaw', 0))), math.cos(math.radians(l.get('yaw', 0)))
        dx, dz = e-l['east'], n-l['north']
        k = 1/(math.hypot(max(0, abs(dx*c-dz*s)-l['width']/2), max(0, abs(dx*s+dz*c)-l['depth']/2))+1.5)**3
        up, all_ = up+k*l['height'], all_+k
    for r in roads:
        for (ax, az, ah), (bx, bz, bh) in zip(r['points'], r['points'][1:]):
            t = max(0, min(1, ((e-ax)*(bx-ax)+(n-az)*(bz-az))/((bx-ax)**2+(bz-az)**2)))
            k = 1/(max(0, math.hypot(e-ax-(bx-ax)*t, n-az-(bz-az)*t)-r['width']/2)+1.5)**3
            up, all_ = up+k*(ah+(bh-ah)*t), all_+k
    return up/all_


PARCELS = len(level)


def tile(e, n, w):
    """Fills a square with level ground, in parts where a pad is in it."""
    far = math.hypot(e, n)
    if far-w > 338 or far+w < 146:
        return
    b = max(-333, min(333, n))
    me = upright(e, n, -1, 1, w+1, w+1)
    ok = far+w*.6 < 338 and e+w/2 < edge(n) and e-w/2 > east_bank(b)+2.5 and far-w*.7 > 150
    if ok and not any(me.meets(upright(l['east'], l['north'], -1, 1, l['width'], l['depth'], l.get('yaw', 0)), 0) for l in level[:PARCELS]):
        level.append(dict(east=e, north=n, width=w, depth=w, height=round(land(e, n), 1)))
    elif w > 8:
        for x in (-w/4, w/4):
            for z in (-w/4, w/4):
                tile(e+x, n+z, w/2)


for i in range(-13, 13):
    for k in range(-13, 13):
        tile(28*i+14, 28*k+14, 28)

# ---- lamps, signs, rails along the ways ---------------------------------------------------------------
site = Site(dict(level=level, roads=roads, put=put))
zone = list(zone_things('vigil'))
taken = Grid()
for b in site.boxes:
    for x in b:
        if x.hi[1]-x.lo[1] > .25 or x.lo[1] > .3:
            taken.add(x, 0)


def clear(e, n, r, low=-3, high=30, ways=True, homes=0.):
    """Nothing within r metres."""
    g = site.ground(e, n)
    if next(taken.hits(upright(e, n, g+low, g+high, 2*r, 2*r), 0), None):
        return False
    if ways and any(way(e, n) < r+k for k in (0,)):
        return False
    return all(math.hypot(e-x, n-z) > r+q+1.2 for _, x, z, q in zone)


def way(e, n):
    """How far the nearest way's edge is."""
    best = 99.
    for r in roads:
        for (ax, az, _), (bx, bz, _h) in zip(r['points'], r['points'][1:]):
            l = (bx-ax)**2+(bz-az)**2
            t = max(0, min(1, ((e-ax)*(bx-ax)+(n-az)*(bz-az))/l)) if l else 0
            best = min(best, math.hypot(e-ax-(bx-ax)*t, n-az-(bz-az)*t)-r['width']/2)
    return best


def stand(id, e, n, yaw=0, h=None, r=.5):
    add(id, e, n, yaw, h)
    g = site.ground(e, n)
    taken.add(upright(e, n, g-1, g+6, 2*r, 2*r), 1)


for e in range(-232, -206, 8):
    for k in (1, -1):
        if clear(e, 7.4*k, .3):
            stand('road_edge', e, 7.4*k, 0 if k < 0 else 180, 0, 4.2)
for r in roads:
    wide = r['kind'] in ('road', 'lane')
    every, off = (24, r['width']/2+1.1) if wide else (13, r['width']/2+.5)
    k = 1
    for e, n, h, yaw, _ in spans(r['points'], every if r['width'] < 13 or len(r['points']) < 20 else 25.6):
        s = math.radians(yaw)
        x, z = e+off*k*math.cos(s), n-off*k*math.sin(s)
        if clear(x, z, .3):
            stand('lamp' if wide else 'bollard', x, z, yaw-90*k, None)
        k = -k
for e, n, t in ((-140, 11, 270), (140, -11, 90), (-104, 56, 300), (-66, 112, 330), (48, 115, 25), (112, 56, 60), (100, -76, 125), (42, -118, 160), (-66, -104, 214), (-112, -48, 245), (270, -13, 90)):
    x, z = e*1.0, n*1.0
    if clear(x, z, .9):
        stand('sign', x, z, t+180, r=1)
# ---- the woods ---------------------------------------------------------------------------------------
def pads(e, n):
    """How far inside a levelled pad, or 0."""
    for l in level:
        s, c = math.sin(math.radians(l.get('yaw', 0))), math.cos(math.radians(l.get('yaw', 0)))
        dx, dz = e-l['east'], n-l['north']
        q = min(l['width']/2-abs(dx*c-dz*s), l['depth']/2-abs(dx*s+dz*c))
        if q > 0:
            return q
    return 0


def in_river(e, n, r):
    b = east_bank(max(-333, min(333, n)))
    return b-2*WIDE-r < e < b+r


yards = Grid()                       # where trucks turn: no tree
for i, p, name, (e, h, n), yaw in site.points('bay', 'door'):
    s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    l, w = (28, 22) if name.startswith('bay') else (4, 3)
    yards.add(upright(e+l/2*s, n+l/2*c, -50, 80, w, l, yaw), 0)

green = Grid()


def grow(id, e, n, r, near=.6, yaw=None):
    """Plants one, if there is room."""
    if math.hypot(e, n) < 108 or in_river(e, n, 5) or e > edge(max(-333, min(333, n)))+4 or not clear(e, n, near) or next(green.hits(upright(e, n, -1, 1, 2*r, 2*r), 0), None):
        return False
    q = upright(e, n, -50, 80, 1, 1)
    if next(yards.hits(q, 0), None):
        return False
    add(id, e, n, rng.uniform(0, 360) if yaw is None else yaw)
    green.add(upright(e, n, -1, 1, 2*r, 2*r), 0)
    return True


def level_at(e, n, r):
    h = [site.ground(e+r*x, n+r*z) for x, z in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))]
    return max(h)-min(h) < .2*r


R = 345
# Beds, benches and planters along the walls of the houses; what is behind a door or a bay stays free.
HOUSES = dict(home_a=8.6, home_b=10.4, home_c=6.8, home_d=6, home_e=7, archive=13, nursery=11, pumphall=12, glasshouse=6, observatory_s=12)
for p in list(put):
    r = HOUSES.get(p['id'][len(A):] if p['id'].startswith(A) else '')
    if not r or math.hypot(p['east'], p['north']) < 125:
        continue
    k = rng.randrange(5)
    for b in range(0, 360, 24):
        for out in (0, 2, 4, 6, 8, 10, 12):              # outward until it is free of the wall
            s_, c_ = math.sin(math.radians(b)), math.cos(math.radians(b))
            e, n = p['east']+(r+out)*s_, p['north']+(r+out)*c_
            id = ('bed', 'lupin', 'bed', 'shrub', 'bench', 'bed', 'fern', 'planter')[(b//24+k) % 8]
            if id in ('bed', 'bench', 'planter') and not level_at(e, n, 2):
                id = 'shrub'
            if grow(id, e, n, dict(bed=2.6, bench=2.2, planter=3).get(id, 1.3), dict(bed=1.9, bench=1.7, planter=2.6).get(id, .7), b if id in ('bed', 'bench') else None):
                break
# Maples in line along the streets, at one hand's distance from the kerb: one looks down the street between them.
for r in roads:
    if r['kind'] not in ('road', 'lane'):
        continue
    for i, (e, n, h, yaw, _) in enumerate(spans(r['points'], 19)):
        s_ = math.radians(yaw)
        for k in (1, -1):
            x, z = e+(r['width']/2+4.6)*k*math.cos(s_), n-(r['width']/2+4.6)*k*math.sin(s_)
            if i % 4 != 3:
                grow('maple', x, z, 4, 1.6)
# Groves: two or three kinds together, clearings between them; closer to each other at the edge of the town.
GROVES = ((('firs', 'fir_a', 'maple'), 'thicket'), (('maple', 'maple', 'fir_c'), 'lupin'), (('firs', 'fir_b', 'fir_c'), 'fern'), (('maple', 'fir_b', 'maple'), 'thicket'))
groves = []
for _ in range(9000):
    e, n = rng.uniform(-R-40, R), rng.uniform(-R, R)
    far = math.hypot(max(e, e*.86), n)
    if far > R or far < 150 or way(e, n) < 15 or pads(e, n) > 8 or not clear(e, n, 7):
        continue
    if any(math.hypot(e-x, n-z) < (29 if far > 275 else 33) for x, z in groves):
        continue
    groves.append((e, n))
    trees, low = rng.choice(GROVES)
    size = rng.uniform(8, 13) if far > 275 else rng.uniform(6.5, 10)
    for i in range(16 if far > 275 else 10):
        a, q = rng.uniform(0, math.tau), size*math.sqrt(rng.random())
        x, z, id = e+q*math.cos(a), n+q*math.sin(a), trees[0] if i == 0 else rng.choice(trees[1:] if trees[0] == 'firs' else trees)
        if id == 'firs':
            x, z = e, n
            if not level_at(x, z, 5):
                id = 'fir_a'
        grow(id, x, z, dict(firs=4.6, fir_a=2.8, fir_b=2.3, maple=3).get(id, 1.8), 5.4 if id == 'firs' else 2.6)
    for i in range(7):
        a = rng.uniform(0, math.tau)
        q = size+rng.uniform(.5, 3.5)
        grow(low if i % 3 else 'shrub', e+q*math.cos(a), n+q*math.sin(a), 3.2 if low == 'thicket' and i % 3 else 1.3, 3 if low == 'thicket' and i % 3 else .8)
    if rng.random() < .5:
        a = rng.uniform(0, math.tau)
        grow(rng.choice(('rock_a', 'rock_b')), e+(size+2)*math.cos(a), n+(size+2)*math.sin(a), 3.4, 3)
# Drifts of flowers and ferns in the clearings.
for _ in range(110):
    e, n = rng.uniform(-240, R), rng.uniform(-R, R)
    if math.hypot(e, n) > R or way(e, n) > 30:
        continue
    id = rng.choice(('lupin', 'lupin', 'fern', 'shrub'))
    for i in range(rng.randint(3, 6)):
        grow(id, e+rng.gauss(0, 3), n+rng.gauss(0, 3), 1.2, .6)
for b in range(0, 360, 8):           # the inside of the loop, behind the arcades: maples in pairs, low green between
    k = b//8 % 5
    e, n = ring(115+rng.uniform(-1, 1), b+rng.uniform(-1, 1))
    grow(('maple', 'maple', 'shrub', 'fir_b', 'lupin')[k], e, n, 2, 1.2)

# The farm north of the city (sites/farm-22.json) has its own ground: no wood of ours on it, but what stands round the home there.
WILD = {A+k for k in ('firs', 'fir_a', 'fir_b', 'fir_c', 'maple', 'thicket', 'shrub', 'fern', 'lupin', 'rock_a', 'rock_b')}
put[:] = [p for p in put if not (p['id'] in WILD and abs(p['east']-131) < 32 and abs(p['north']-296) < 32 and math.hypot(p['east']-112, p['north']-275) > 13)]

# ---- the people --------------------------------------------------------------------------------------
JOB = dict(station='surveyor', tunnel='grower', archive='analyst', nursery='botanist', pumphall='tech', observatory='planner', terminal='steward',
           arcade='trader', stall='trader', basin='sampler', glasshouse='botanist', bridge='rigger')
site = Site(dict(level=level, roads=roads, put=put))
zone_file = json.loads((ROOT/'server/data/frontier/zones/vigil.json').read_text(encoding='utf8'))
nodes = []
for x in zone_file['entities']:                     # what the live landing has, where it has it
    row = dict(east=x['pos'][0], north=x['pos'][2])
    if x['type'] == 'node':
        nodes.append(dict({'def': x['def']}, **row, grade=x['grade']))
    elif x['def'] not in ('npc.assembly.recruiter', 'npc.assembly.quartermaster'):    # those two come to the marks `recruit` and `store`
        people.append(dict({'def': x['def']}, **row, height=.06, yaw=x['yaw'], **({'route': [[q[0], q[2], .06] for q in x['route']]} if 'route' in x else {})))
GUARD, GUN = 'npc.assembly.guard', 'npc.assembly.gunner'      # the garrison (docs/FRONTIER-WAR.md): no rounds, no jobs
for p in people:
    if p['def'] in ('npc.haven.guard', 'npc.haven.sentry'):
        p.pop('route', None)
        p['def'] = GUARD
marks, count = [], {}
POSTS = {'checkpoint': (0, 1, 2, 3), 'bridge': (1,), 'bridge_tall': (0,), 'arcade': (0, 2, 4), 'observatory': (1,), 'archive': (0,)}    # with those of the landing, the two at the river, the one in the terminal and the two in the halls: 16


def back(e, n, h, yaw):
    """Where one steps back to from a machine: somewhere free behind the worker, with nothing in between."""
    for a in (30, -30, 60, -60, 90, -90, 150, 180):
        for d in (3, 2, 1.4):
            q = math.radians(yaw+180+a)
            x, z = e+d*math.sin(q), n+d*math.cos(q)
            if next(site.grid.hits(upright((e+x)/2, (n+z)/2, h+.45, h+1.9, .8, d+.8, yaw+180+a), 0), None):
                continue
            if site.ground(x, z) != site.ground(e, n):                  # one keeps to the height one starts at
                continue
            if h-site.ground(e, n) < .5 or next(site.grid.hits(upright(x, z, h-.3, h-.1, .3, .3), 0), None):
                return [round(x, 2), round(z, 2), round(h, 2)]


MARKS = {('terminal', 'work.0'): 'recruit', ('terminal', 'work.1'): 'store', ('archive', 'capture'): 'capture', ('archive', 'stock.1'): 'counter'}
for i, p, name, (e, h, n), yaw in site.points('work', 'post', 'capture', 'stock'):
    kind = p['id'][len(A):] if p['id'].startswith(A) else ''
    post = name.startswith('post')
    if (kind, name) in MARKS:                        # somebody of the faction stands there: no worker
        marks.append(dict(id=MARKS[kind, name], east=round(e, 2), north=round(n, 2), height=round(h, 2)))
        if name != 'capture':
            continue
    c = count[kind, post] = count.get((kind, post), -1)+1
    at = dict(east=round(e, 2), north=round(n, 2), height=round(h, 2), yaw=round(yaw))
    if post:
        if c in POSTS.get(kind, ()):
            people.append({'def': GUN if kind in ('arcade', 'observatory', 'archive') and c % 4 != 2 else GUARD, **at})
    elif name.startswith('work') and JOB.get(kind) and c < dict(glasshouse=3, stall=9, arcade=8, basin=2, tunnel=8, observatory=4).get(kind, 6):
        s, k = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
        away = back(e, n, h, yaw)
        if away:                                    # to and fro: who has no way to go does not work either
            people.append({'def': 'npc.haven.'+JOB[kind], 'east': away[0], 'north': away[1], 'height': away[2], 'yaw': round(yaw), 'route': [[at['east'], at['north'], at['height']]],
                           'jobs': [dict(stop=0, action='shop' if JOB[kind] == 'trader' else 'service', face=[round(e+1.4*s, 2), round(n+1.4*k, 2), round(h, 2)])]})
        else:
            people.append({'def': 'npc.haven.'+JOB[kind], **at})


def walk(job, *line):
    h = [round(site.ground(*q), 2) for q in line]
    people.append({'def': 'npc.haven.'+job, 'east': line[0][0], 'north': line[0][1], 'height': h[0], 'yaw': 0, 'route': [[*p, k] for p, k in zip(line[1:], h[1:])]})


walk('porter', (-22, 40), (-22, 20), (-24, 8), (-40, -3))
walk('porter', (34, 30), (22, 28), (22, 70), (30, 78))
walk('runner', (-60, 0), (-92, 0), (-116, 0))
walk('runner', (60, 0), (92, 0), (116, 0))
walk('runner', (-20, -66), (0, -72), (0, -96), (0, -112))
walk('surveyor', (0, 118), (0, 131), (3, 180), (-3, 230))
walk('surveyor', (0, -131), (-3, -180), (3, -230))
walk('runner', (62, -10), (62, -52), (28, -62.8))
walk('runner', (-62, -20), (-60, -56), (-28, -62.8))
walk('botanist', (-28, 252), (-96, 252), (-160, 250))
walk('runner', (58, 262), (108, 256), (156, 240), (196, 205))
walk('runner', (110, -302), (152, -268), (206, -236))
walk('tech', (-236, -16), (-240, -30), (-236, -50))
walk('runner', (-240, 8.8), (-290, 9.5), (-330, 9.5))
for e, n, yaw in ((-372, 7.6, 270), (-372, -7.6, 270)):      # before the west gate, one at each side of the road
    people.append(dict({'def': GUARD}, east=e, north=n, height=round(site.ground(e, n), 2), yaw=yaw))
people.append(dict({'def': GUARD}, east=59, north=43, height=.08, yaw=270))   # in the terminal, in sight of the recruiter and the quartermaster: it is safe ground
if next(site.grid.hits(upright(59, 43, .5, 1.8, .8, .8), 0), None):
    raise SystemExit('no room for the guard in the terminal')
walk('runner', (222, -34), (250, -34), (200, -34))
walk('sampler', (-190, -166), (-138, -166), (-86, -166))

if __name__ == '__main__':
    J = [('aqueduct', 'aqueduct'), ('aqueduct', 'aqueduct_river'), ('aqueduct_river', 'aqueduct_river'), ('aqueduct', 'aqueduct_head'), ('aqueduct_head', 'aqueduct_river'),
         ('observatory', 'skybridge'), ('observatory_s', 'skybridge'), ('terrace', 'terrace'), ('steps', 'terrace'), ('cascade', 'terrace'), ('crag', 'crag'), ('crag', 'falls'), ('falls', 'falls'),
         ('planter', 'maple'), ('island', 'maple'), ('road_edge', 'road_edge'), ('low_wall', 'low_wall'), ('aqueduct', 'tank')]
    write('A0', dict(zone='vigil', gates=[[-405, 0, 270], [372, 37, 71]], join=J, level=level, cut=cut, roads=roads, put=put, marks=marks, people=people, nodes=nodes))
    guards = [p for p in people if p['def'] in (GUARD, GUN)]
    if len(put) > 3400 or len(people) > 110 or len(guards) > 16 or len(marks) != 4:
        raise SystemExit(f'too much, or a mark is missing: {len(put)} {len(people)} {len(guards)} {marks}')
    print(len(put), 'pieces,', len(level), 'pads,', len(people), 'people,', len(guards), 'of them guards')
