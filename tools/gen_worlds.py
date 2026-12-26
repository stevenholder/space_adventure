#!/usr/bin/env python3
"""The four planets beside Haven (docs/WORLDS.md): their cities and outposts.

    python tools/gen_worlds.py        writes server/data/{tidemark,cinderbank,ilex,conflict}
    python tools/gen_worlds.py check  says whether what is there is what it would write

A city is laid out here and not by hand: some hundred buildings on a grid of
streets, each with the boxes that stop a body (SOLIDS). Zone coordinates are
metres, x to the east and z to the north of the middle; yaw turns +Z to +X.
"""
import json
import math
import random
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'server/data'

# What stops a body in each model: middle and half size of boxes, x, y, z, as
# the model stands in the game. The models are the same on both sides.
def pair(x, y, z, a, b, c):
    return [(x, y, z, a, b, c), (-x, y, z, a, b, c)]


SOLIDS = {
    'tidemark.citadel': pair(17, 16, 0, 7.4, 17.5, 8.6) + [(0, 38, 0, 24, 8, 8)],
    'tidemark.tower': [(0, 9, 0, 10, 11, 8), (0, 29, 0, 7.8, 9, 6.3), (0, 46, 0, 5.6, 9, 4.8)],
    'tidemark.flats': [(0, 5.8, 0, 11.4, 7, 6), (-3.6, 15, -.8, 6.4, 2.5, 4.4)],
    'tidemark.house': [(0, 2.6, 0, 6, 3, 5), (0, 6.6, 0, 4.2, 1.2, 5)],
    'tidemark.light': [(0, 14, 0, 3.6, 15.5, 3.6), (0, 31, 0, 3, 4, 3), (0, .2, 0, 5, 1.2, 5)],
    'tidemark.hall': [(0, 6, 0, 15.2, 7.4, 11)],
    'tidemark.wall': [(0, 1.6, .2, 8, 3.2, 2.2)],
    'tidemark.crane': [(0, 15, -1.6, 2.8, 3.4, 4.6)] + pair(3.9, 2, 3.4, .9, 2.2, 1.2) + pair(3.9, 2, -3.4, .9, 2.2, 1.2),
    'tidemark.bell': [(0, 0, 0, 4.3, .7, 4.3), (0, 1, 0, 2.9, .4, 2.9), (0, 7, 0, 3.2, .6, 1.1)] + pair(1.9, 4, 0, .7, 2.8, .9),
    'cinderbank.council': pair(19.6, 6, 0, 6, 7.5, 12) + pair(25.5, 2, 11, 2.6, 3, 2.6) + pair(25.5, 2, -11, 2.6, 3, 2.6)
        + [(0, 17.6, 0, 14, 4.4, 9.8), (0, 25.6, 0, 8.4, 3.6, 8.7), (0, 4, -1, 3.6, 5.5, 3.6), (0, 40, -1, 2.6, 12, 2.6)],
    'cinderbank.tower': [(0, 3, 0, 5.2, 4.5, 4.4), (0, 30, 0, 8.4, 20, 6.8)]
        + pair(8, 5, 6, 1.4, 6.5, 1.4) + pair(8, 5, -6, 1.4, 6.5, 1.4),
    'cinderbank.row': [(0, 4, 0, 12, 5.2, 5.8), (0, 10, 0, 11.6, 1.6, 5.4)],
    'cinderbank.shop': [(0, 3.4, 0, 9.1, 4.6, 7.2), (0, 9, 0, 8.8, 1.6, 6.8)],
    'cinderbank.foundry': [(0, 5.4, 0, 15.8, 6.6, 13.2), (0, 14, 0, 14.4, 2.4, 13)],
    'cinderbank.stack': [(0, 7, 0, 5.4, 8.5, 5.4), (0, 24, 0, 3, 10.5, 3)],
    'cinderbank.rampart': [(0, 2, 0, 8, 4.9, 2.4)],
    'cinderbank.belt': [(0, 10.8, 0, 12, 2.2, 2.1), (-9, 3, 3.4, .9, 4, .9), (-9, 3, -3.4, .9, 4, .9)],
    'cinderbank.ladle': [(0, .1, 0, 4.2, .9, 4.2), (0, 5.4, 0, 2.2, 2, 2.2), (0, 1.6, 2.6, 2.2, .6, .9)] + pair(3.3, 4, 0, .8, 3.2, .8),
    'ilex.capitol': [(0, 7, 0, 12.4, 8, 7), (0, 7, 0, 7, 8, 12.4), (0, 7, 0, 10, 8, 10), (0, 11.6, 0, 20, 1.4, 20), (0, 19, 0, 9.4, 7, 9.4),
                     (0, 36, 0, 1.4, 11, 1.4), (0, -.4, 0, 22, 1, 9), (0, -.4, 0, 9, 1, 22), (0, -.4, 0, 16.4, 1, 16.4)],
    'ilex.tower': [(0, 4, 0, 4.4, 5.6, 4.4), (0, 26, 0, 3.4, 18, 3.4)]
        + [(0, z, 0, r*.76, 2.6, r*.76) for z, r in ((12, 9.6), (21, 12), (30, 10), (40, 13.6))],
    'ilex.pod': [(0, 4, 0, 4.4, 3.6, 4.4), (0, 4, 0, 5.8, 2, 2.6), (0, 4, 0, 2.6, 2, 5.8)],
    'ilex.cluster': [(0, 11, 0, 2.6, 12.5, 2.6), (0, 24, 0, 4.4, 1.2, 4.4)]
        + [(6.4*math.cos(math.tau*i/6), 5.9+2.7*i, 6.4*math.sin(math.tau*i/6), 3.2, 2.2, 3.2) for i in range(6)],
    'ilex.tree': [(0, 8, 0, 1.7, 10, 1.7), (0, 24, 0, 8, 2.6, 8)],
    'ilex.glasshouse': [(0, 3.4, 0, 6.1, 3.9, 12.6)],
    'ilex.loop': [(-9, 5, 0, .9, 6, .9), (0, 12.9, 0, 12, .6, 3.6)],
    'ilex.portal': pair(6.7, 3.6, 0, 1.4, 4.6, 2) + [(0, 11, 0, 4.4, 1, 1.8)],
    'ilex.planter': [(0, .4, 0, 3, .8, 3)],
    'field.shelter': [],
}

FACTION = {
    'compact': dict(kit='tidemark', seat='citadel', tall='tower', rows=['flats', 'house'], works=['hall'], mark='bell',
                    wall='wall', extra='crane', high='light', nodes=['node.ice', 'node.silica', 'node.ore.iron', 'node.ore.copper']),
    'league': dict(kit='cinderbank', seat='council', tall='tower', rows=['row', 'shop'], works=['foundry'], mark='ladle',
                   wall='rampart', extra='belt', high='stack', nodes=['node.ore.iron', 'node.ore.copper', 'node.sulfur', 'node.carbon']),
    'assembly': dict(kit='ilex', seat='capitol', tall='tower', rows=['cluster', 'pod'], works=['glasshouse'], mark='planter',
                     wall='', extra='loop', high='tree', nodes=['node.resin', 'node.crystal', 'node.carbon', 'node.silica']),
}
SERVICES = ['npc.quartermaster', 'npc.bank', 'npc.workbench', 'npc.forge', 'npc.dispatcher']
WALKERS = ['courier', 'porter', 'steward', 'trader', 'runner', 'custodian', 'guard', 'sentry']


def r(v):
    v = round(v, 3)
    return int(v) if v == int(v) else v


class Site:
    def __init__(self, faction):
        self.f = FACTION[faction]
        self.props, self.colliders, self.entities, self.yards = [], [], [], []

    def put(self, key, x, z, yaw=0, solid=True):
        name = key if '.' in key else self.f['kit']+'.'+key
        self.props.append(dict(asset='struct.'+name, pos=[r(x), 0, r(z)], yaw=r(yaw % 360)))
        a = math.radians(yaw)
        for bx, by, bz, *half in SOLIDS.get(name, []) if solid else []:
            self.colliders.append(dict(kind='box', pos=[r(x+bx*math.cos(a)+bz*math.sin(a)), r(by), r(z-bx*math.sin(a)+bz*math.cos(a))],
                                       half=[r(h) for h in half], yaw=r(yaw % 360)))

    def road(self, a, b, key='street', skip=()):
        (ax, az), (bx, bz) = a, b
        n = round(math.hypot(bx-ax, bz-az)/12)
        for i in range(n+1):
            x, z = ax+(bx-ax)*i/n, az+(bz-az)*i/n
            if not any(abs(x-s[0]) < s[2] and abs(z-s[1]) < s[3] for s in skip):
                self.put(key, x, z, 90 if az == bz else 0)

    def npc(self, name, x, z, yaw=0, route=()):
        e = dict(type='npc', pos=[r(x), 0, r(z)], yaw=yaw)
        e['def'] = name
        if route:
            e['route'] = [[r(p[0]), 0, r(p[1])] for p in route]
        self.entities.append(e)

    def node(self, name, x, z, grade=0):
        e = dict(type='node', pos=[r(x), 0, r(z)], yaw=0)
        e['def'] = name
        if grade:
            e['grade'] = grade
        self.entities.append(e)

    def yard(self, id, x, z, yaw, put, people=()):
        """Kit pieces on one plane, level at (x, z): what is solid of them comes from the kit."""
        self.yards.append(dict(id=id, pos=[r(x), 0, r(z)], yaw=r(yaw % 360),
                               put=[dict(asset='struct.'+a, at=[r(v) for v in at], **(dict(yaw=yaw) if yaw else {})) for a, at, yaw in put]))
        if people:
            self.yards[-1]['people'] = people

    def field(self, port):
        """The landing field: ships are parked at x 0, z 25 to 95, the shuttle at the port."""
        for z in (31, 61, 91):
            self.put('pad', 0, z)
        self.put('pad', *port)
        self.put('field.shelter', port[0]-19, port[1], 90)
        for z in (45, 75):
            for x in (-16, 16):
                self.put('lamp', x, z)

    def services(self):
        for i, name in enumerate(SERVICES):
            x = -13+6.5*i
            self.npc(name, x, -12.5, 0)
            self.put('lamp', x+3.25, -15)

    def zone(self, id, dir, level, **more):
        return dict(id=id, origin_dir=dir, **more, flatten_radius=level, flatten_falloff=60,
                    entities=self.entities, props=self.props, colliders=self.colliders, **(dict(yards=self.yards) if self.yards else {}))


def city(faction, seed):
    s, rng = Site(faction), random.Random(seed)
    f = s.f
    s.field((-34, 60))
    s.services()
    seat = (0, -114)
    # The square before the seat, and the one everybody arrives on.
    for x in range(-24, 25, 12):
        for z in (0, -12):
            s.put('paving', x, z)
        for z in range(-84, -150, -12):
            s.put('paving', x, z)
    s.put(f['seat'], *seat)
    for x in (-20, 20):
        s.put(f['mark'], x, -76)
        for z in (-66, -88, -140):
            s.put('lamp', x*1.45, z)
    # Streets: three from the east to the west, five from the north to the south.
    square = (0, -114, 31, 37)
    for z in (-30, -72, -156):
        s.road((-144, z), (144, z), skip=[square])
    for x in (-48, 48, -96, 96):
        z0 = 96 if abs(x) == 48 else 60
        s.road((x, z0), (x, -168))
    s.road((0, -42), (0, -66))
    for x in (-48, 48):
        for z in range(-150, 91, 24):
            if z not in (-30, -72):
                s.put('lamp', x+7*(1 if x > 0 else -1), z)
    for z in (-30, -72):
        for x in (-132, -108, -84, -60, 60, 84, 108, 132):
            s.put('lamp', x, z+7)
    # Lots, 36 by 30, between them. The tall ones stand along the way to the seat.
    lots = [(x, z) for x in (-120, -72, 72, 120) for z in (-135, -93, -51, 3, 47)]
    s.put(f['tall'], -25, -50, 90)
    s.put(f['tall'], 25, -50, 270)
    kinds = {}
    for k, (x, z) in enumerate(lots):
        kinds[x, z] = 'tall' if (abs(x), z) in ((72, -93), (120, -51)) else 'works' if (abs(x), z) in ((72, 47), (120, -135)) else 'rows'
    for (x, z), kind in kinds.items():
        if kind == 'tall':
            s.put(f['tall'], x-8*(1 if x > 0 else -1), z, 90 if x < 0 else 270)
            s.put(f['rows'][1], x+10*(1 if x > 0 else -1), z-6, rng.choice((0, 180)))
            s.put(f['mark'], x+9*(1 if x > 0 else -1), z+9)
        elif kind == 'works':
            s.put(f['works'][0], x, z, 90 if x < 0 else 270)
        else:
            big, small = f['rows']
            first = rng.random() < .5
            for i, dz in enumerate((-8, 8)):
                if (i == 0) == first:
                    s.put(big, x-(0 if faction != 'assembly' else 9), z+dz, 0 if dz > 0 else 180)
                    if faction == 'assembly':
                        s.put(big, x+9, z+dz, 40)
                else:
                    for dx in (-9.6, 9.6):
                        s.put(small, x+dx, z+dz, 0 if dz > 0 else 180)
    # The skyline at the corners, and what the city lives on.
    for x in (-172, 172):
        s.put(f['high'], x, -110)
        s.put(f['high'], x*.86, 98)
        s.put(f['extra'], x*.93, -30, 90 if x < 0 else 270)
        s.put(f['extra'], x*.93, 26, 90 if x < 0 else 270)
    if faction == 'league':
        for x in (-60, -36, 36, 60):
            s.put('belt', x, -180)
    if faction == 'assembly':
        for i in range(-6, 7):
            s.put('loop', i*24, -176)
        for x in (-48, 48):
            s.put('portal', x, 108)
        for i in range(30):
            a = math.tau*(i+.5)/30
            x, z = 202*math.sin(a), 202*math.cos(a)
            if min(abs(x-c) for c in (-96, -48, 0, 48, 96)) > 9:
                s.put('tree', x*(1+.06*rng.random()), z*(1+.06*rng.random()), rng.randrange(360))
    else:
        # The wall all round, open where a road or the field meets it.
        for i in range(74):
            a = math.tau*(i+.5)/74
            x, z = 190*math.sin(a), 190*math.cos(a)
            if min(abs(x-c) for c in (-96, -48, 48, 96)) > 13 and not (z > 0 and abs(x) < 62) and abs(z+30) > 13:
                s.put(f['wall'], x, z, math.degrees(a))
    # People going about, and guards.
    loop = [(-20, 4), (-42, 2), (-42, -36), (-6, -36), (-6, -60), (6, -60), (6, -36), (42, -36), (42, 2), (20, 4)]
    for i, name in enumerate(WALKERS[:6]):
        path = loop[i:]+loop[:i]
        s.npc('npc.haven.'+name, *path[0], 0, path[1:])
    for x in (-9, 9):
        s.npc('npc.haven.'+('guard' if x < 0 else 'sentry'), x*.7, -98.5 if faction != 'assembly' else -84, 0)
    s.npc('npc.haven.marshal', -46, 47, 90)
    for i in range(16):
        a = math.tau*(i+.25)/16
        s.node(f['nodes'][i % 4], 218*math.sin(a), 218*math.cos(a))
    return s


def ring(a, r=242):
    """A point at the atlas's angle a, 0 in the east and counted to the north."""
    return r*math.cos(math.radians(a)), r*math.sin(math.radians(a))


def worker(name, h, *stops, start=None):
    """One of a yard's people, on the floor at height h, going round its stops for ever: (U, V), or
    (U, V, what is done there, U and V of what they look at, what it takes)."""
    first = start or stops[0]
    stops = [*stops[1:], stops[0]]
    e = {'type': 'npc', 'def': 'npc.haven.'+name, 'pos': [first[0], h, first[1]], 'yaw': 0, 'route': [[s[0], h, s[1]] for s in stops]}
    jobs = [dict(stop=i, action=s[2], face=[s[3], h, s[4]], **(dict(when=s[5]) if len(s) > 5 else {})) for i, s in enumerate(stops) if len(s) > 2]
    return e | (dict(jobs=jobs) if jobs else {})


def quay_people():
    """Who works at Outer Quay. What needs the lift ("lift") waits for it at its post."""
    f, t, p = .08, 6, 4   # hall, galleries, landing deck
    return [
        # Dry Seal's clerk: the desk, the lockers, the table with the papers
        worker('planner', f, (-24.6, 3.4, 'service', -24.6, 2), (-29.2, 9.6, 'watch', -29.2, 11), (-27.8, 7.4, 'service', -27.8, 6)),
        # the cart's driver: the charger, the desk at the end of the way in, the roller bed of the inspection
        worker('runner', f, (-21.7, -14.6, 'service', -23.4, -14.6), (-27.4, -11, 'watch', -28, -19), (-27.2, -2.2, 'signal', -26, -.6), (-19, -2.2),
               (-18.7, 1.2, 'service', -16.5, 1.2, 'lift'), (-16.6, -3.5), (-16.6, -13.2)),
        # the workshop: a bench on each side, what is banded goes from the racks to the inspection desk
        worker('fitter', f, (-21.5, -10.8, 'service', -21.5, -9.6), (-26.4, -10.8), (-26.4, -7.4), (-21.5, -7.4, 'service', -21.5, -8.7), (-26.4, -7.4), (-26.4, -10.8)),
        worker('porter', f, (-32.6, -8.8, 'load', -34.6, -8.8), (-29.4, -3.4), (-26.6, -2, 'deliver', -26, -.6), (-29.4, -3.4), (-32.4, -5.6, 'watch', -34.6, -5.6)),
        # the hoist's power and the bench for its rollers
        worker('rigger', f, (15.4, -9.6, 'service', 15.4, -11.4), (17.2, -6.4), (19.2, -2), (19.2, 14.2), (15, 15.4, 'service', 15, 16.9), (19.2, 14.2), (19.2, -2), (17.2, -6.4)),
        # Control: one at the hoist's desk, one goes to and fro
        worker('controller', t, (15.9, 4.4, 'service', 14.8, 4.4, 'lift'), (16.6, 6.4), (15.9, 8.4, 'watch', 0, 4)),
        worker('yardmaster', t, (20.4, 9.6, 'watch', 0, 6), (25.6, 9.6, 'service', 25.6, 11), (25.6, 3, 'watch', 26, -20)),
        # who looks on, over the way in
        worker('courier', t, (-12.3, 7.2, 'meet', 0, 6), (-12.8, 9.4), (-12.3, 13.6, 'watch', 0, 10), (-12.8, 9.4)),
        worker('custodian', t, (-12.3, 8.7, 'meet', 0, 6), (-12.8, 9.9), (-17, 9.9), (-17, 14, 'watch', -10, 14), (-17, 9.9), (-12.8, 9.9)),
        # the deck: beside the curtain, never under the ship
        worker('marshal', p, (23.6, 40, 'signal', 0, 50, 'lift'), (23.6, 58, 'watch', 0, 64), (31, 58, 'watch', 60, 60), (31, 40)),
    ]


def launch_yard(s, name, a, k, first, last, joins, stand):
    """The launch yard of a home capital (docs/visual/homes/launch), site 4 of the atlas, and its haul road.

    One frame, the atlas's: U to the right and V ahead of the hall's middle, 268 m out at the angle a. Everything in
    it is at rest: platform down, bridge in, doors and gates shut. What moves it is the freight's state. k: what its
    pieces begin with. The road's pieces, 4 degrees each, go from first to last; joins: those a street meets."""
    s.yard(name, *ring(a, 268), 90-a, [
        (k+'hall', (0, 0, 0), 0), (k+'jetty', (0, 0, 0), 0), (k+'pad', (0, 0, 0), 0), (k+'fit', (0, 0, 0), 0), (k+'apron', (0, 0, 0), 0),
        (k+'platform', (0, 0, 2), 0), (k+'leaf', (0, 4, 24), 0),
        (k+'door', (-4, 6, 18.35), 0), (k+'door', (4, 6, 18.35), 180),
        *((k+'gate', (8.75, .08, v), 0) for v in (8, 1, -6)), (k+'gate', (-8.75, .08, .8), 0),
        *stand], quay_people())
    for b in range(first, last+1, 4):
        s.put(k+'road'+('_in' if b in joins else '_out' if b-a in (-10, -6, 6) else ''), *ring(b), 90-b)


def outer_quay(s):
    """Lantern Reach, on the shore: from Coil House, site 3, to where the street at z -30 comes out of the city."""
    launch_yard(s, 'outer_quay', 343, 'compact.quay_', 285, 353, (353,), [
        # what waits outside: containers along the fence, a truck in its bay, a cart at the charger
        ('compact.container', (-47.6, -.76, 4.5), 90), ('compact.container_pale', (-47.6, -.77, 11), 90),
        ('compact.container_pale', (47.6, -.76, 5), 90), ('compact.container', (47.5, 1.9, 5.3), 86), ('compact.container', (44.2, -.7, 9.5), 12),
        ('compact.truck', (45.4, -.7, -9.4), 0), ('compact.cart', (-23.6, .08, -14.9), 0), ('compact.cart', (-31.3, .08, 6.6), 90)])
    for x in range(156, 229, 12):
        s.put('street', x, -30, 90)
    s.yard('coil_house_road', *ring(282.6), 180-282.6, [('compact.quay_road_end', (0, 0, 0), 0)])
    s.yard('outer_quay_sign', 205, -39.5, 270, [('compact.quay_sign', (0, 0, 0), 0)])


def trestle_yard(s):
    """Hearthfall, on the rim of the southern pit. The atlas has it at 36 degrees, where the ground under its deck rises to
    65 m; at 278 it lies level under the hall and falls away before it. The road goes by Rim Scale (222) and Three Stacks
    (165) to Press Hall (112), and the street at x 96 meets it."""
    k = 'league.yard_'
    launch_yard(s, 'trestle_yard', 278, k, 116, 296, (292, 296), [
        ('league.freight', (-47.6, -.76, 4.5), 90), ('league.skip', (-47.6, -.77, 11.6), 90),
        ('league.freight', (47.6, -.76, 5), 90), ('league.freight', (47.5, 1.9, 5.3), 86), ('league.skip', (44.2, -.7, 9.5), 12),
        ('league.yard_truck', (45.4, -.7, -9.4), 0), ('league.yard_cart', (-23.6, .08, -14.9), 0), ('league.yard_cart', (-31.3, .08, 6.6), 90),
        (k+'stacks', (0, 0, 0), 0)])
    for z in (-204, -192, -180):
        s.put('street', 96, z)
    s.yard('press_hall_road', *ring(113.6), 180-113.6, [(k+'road_end', (0, 0, 0), 0)])
    s.yard('trestle_yard_sign', 86.5, -205, 180, [(k+'sign', (0, 0, 0), 0)])


def outpost(faction, seed):
    s = Site(faction)
    f = s.f
    s.field((-34, 60))
    s.services()
    for x in (-12, 0, 12):
        for z in (0, -12):
            s.put('paving', x, z)
    s.put(f['tall'], 0, -46)
    s.put(f['mark'], 0, -27)
    s.put(f['works'][0], -44, -34, 90)
    s.put(f['rows'][0], 40, -40, 270)
    s.put(f['rows'][1], 42, -14, 270)
    s.put(f['rows'][1], -40, 0, 90)
    s.put(f['high'], 48, 36)
    s.put(f['extra'], 66, 12, 270)
    s.road((-12, -24), (-12, -72))
    s.road((12, -24), (12, -72))
    s.road((-60, -66), (60, -66))
    for x in (-24, 24):
        for z in (-24, -60):
            s.put('lamp', x, z)
    n = 38
    for i in range(n):
        a = math.tau*(i+.5)/n
        x, z = 98*math.sin(a), 98*math.cos(a)
        if z > 60 or abs(x) < 20 or abs(z) < 12:
            continue
        if f['wall']:
            s.put(f['wall'], x, z, math.degrees(a))
        elif i % 2:
            s.put('tree', x, z, i*47)
    s.npc('npc.haven.courier', -20, 6, 0, [(-20, -20), (20, -20), (20, 6)])
    s.npc('npc.haven.guard', -7, -34, 0)
    s.npc('npc.haven.sentry', 7, -34, 0)
    s.npc('npc.haven.marshal', -46, 47, 90)
    s.npc('npc.haven.breaker', 26, -26, 90, [(26, -50), (30, -58)])
    for i in range(12):
        a = math.tau*(i+.5)/12
        s.node((f['nodes']+['node.wreck', 'node.crystal'])[i % 6], (150+14*(i % 3))*math.sin(a), (150+14*(i % 3))*math.cos(a), 3)
    return s


def text(v, ind=0):
    """JSON with one row a line."""
    s = json.dumps(v, ensure_ascii=False)
    if len(s)+ind <= 168 or not isinstance(v, (dict, list)):
        return s
    pad = ' '*(ind+2)
    if isinstance(v, dict):
        return '{\n'+',\n'.join(pad+json.dumps(k)+': '+text(x, ind+2) for k, x in v.items())+'\n'+' '*ind+'}'
    return '[\n'+',\n'.join(pad+text(x, ind+2) for x in v)+'\n'+' '*ind+']'


def world(id, name, radius, seed, zones, herds, missions):
    def at(east, north):
        d = [east/radius, 1, north/radius]
        n = math.hypot(*d)
        return [round(c/n, 9) for c in d]
    out = {'planets.json': dict(default=id, planets=[dict(id=id, name=name, radius=radius, seed=seed)]),
           'missions.json': dict(missions=missions),
           'wildlife.json': dict(herds=[dict(id='herd.%s.%d' % (id, i), count=n, origin_dir=at(x, z), spread=7, wander=8, **{'def': what})
                                        for i, (what, n, x, z) in enumerate(herds)])}
    for z in zones:
        out['zones/%s.json' % z['id']] = z
    return {'%s/%s' % (id, k): text(v)+'\n' for k, v in out.items()}


def missions(id, what, name, story):
    return [dict(id='mission.%s.fetch' % id, type='fetch', name='Yard scrap', text='Bring ten scrap to any board. Turn in before spending it.',
                 item='mat.scrap', count=10, reward=180, board=True),
            dict(id='mission.%s.cull' % id, type='kill', name=name, text=story, archetype=what, count=4, reward=200, board=True)]


YARD = dict(tidemark=outer_quay, cinderbank=trestle_yard)


def build():
    out = {}
    safe = dict(security='safe', safe_radius=4713)  # the whole planet: its faction polices it
    for id, name, faction, seed, herd, title, story in (
            ('tidemark', 'Tidemark', 'compact', 20127, 'mob.blob.fish', 'Slipway pests', 'Accept before hunting. Cull 4 marked strays on the shore 270 m from the square.'),
            ('cinderbank', 'Cinderbank', 'league', 30211, 'mob.blob.cactoro', 'Belt gnawers', 'Accept before hunting. Cull 4 marked strays 270 m from the square.'),
            ('ilex', 'Ilex', 'assembly', 40361, 'mob.blob.mushnub', 'Seed thieves', 'Accept before hunting. Cull 4 marked strays 270 m from the square.')):
        site = city(faction, seed)
        if id in YARD:
            YARD[id](site)
        zone = site.zone('capital', [0, 1, 0], 290, **safe)
        out |= world(id, name, 1500, seed, [zone], [(herd, 5, 268, 40), (herd, 5, -262, -60)], missions(id, herd, title, story))
    third = round(math.sqrt(3)/2, 12)
    zones = [outpost(f, i).zone(z, d, 260, security='safe', safe_radius=110) for i, (z, f, d) in enumerate((
        ('watch', 'compact', [0, 1, 0]), ('crossing', 'league', [third, -.5, 0]), ('vigil', 'assembly', [-third, -.5, 0])))]
    out |= world('conflict', 'Contested Frontier', 2500, 50543, zones, [('mob.blob.orc', 5, 330, 60), ('mob.blob.orc', 5, -320, -80)],
                 missions('conflict', 'mob.blob.orc', 'Claim jumpers', 'Accept before hunting. Cull 4 marked raiders 330 m from Breakwater Landing.'))
    return out


if __name__ == '__main__':
    files = build()
    if sys.argv[1:] == ['check']:
        stale = [k for k, v in files.items() if not (DATA/k).exists() or (DATA/k).read_text(encoding='utf8') != v]
        sys.exit('stale, run tools/gen_worlds.py: '+', '.join(stale) if stale else 0)
    for k, v in files.items():
        (DATA/k).parent.mkdir(parents=True, exist_ok=True)
        (DATA/k).write_text(v, encoding='utf8', newline='\n')
        z = json.loads(v)
        if 'props' in z:
            print(k, len(v), 'bytes', len(z['props']), 'props', len(z['colliders']), 'colliders', len(z['entities']), 'entities')
