"""What the frontier's site layouts share: the pieces' solids, and the checks of a finished layout.

    python3 art/tools/sites/layout.py A0 [A0 ...]      checks server/data/frontier/sites/<ID>.json

Metres east and north of the node, yaw as in the game: 0 looks north, 90 east. The checks:
nothing stands in anything else, no door or bay is shut off, roads and paths are clear, what the
zone file puts there (services, nodes, pads) is free, and a truck of 8 x 2.8 m that turns in 10 m
gets from the edge of the site to every bay and out again.
"""
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SITES = ROOT/'server/data/frontier/sites'
ROWS = {r['id']: r for r in json.loads((ROOT/'art/manifest.json').read_text(encoding='utf8'))['assets']}
FLOOR = .08                         # how far a building's floor lies over its place
FLAT = .36                          # a wheel rolls over what is lower
TRUCK = (8., 2.8, 3.6)
TURN = 10.


def _turn(q, v):
    x, y, z, w = q
    t = 2*(y*v[2]-z*v[1]), 2*(z*v[0]-x*v[2]), 2*(x*v[1]-y*v[0])
    return (v[0]+w*t[0]+y*t[2]-z*t[1], v[1]+w*t[1]+z*t[0]-x*t[2], v[2]+w*t[2]+x*t[1]-y*t[0])


@lru_cache(None)
def piece(id):
    """The solids of a piece as (middle, three axes, halves), and its points."""
    if id not in ROWS:
        raise SystemExit(f'{id} is not in art/manifest.json')
    path = (ROOT/'art'/ROWS[id]['file']).with_suffix('.solids.json')
    if not path.exists():
        return (), ()
    doc = json.loads(path.read_text(encoding='utf8'))
    axes = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    return tuple((tuple(s['center']), tuple(_turn(s['quat'], a) for a in axes), tuple(s['half'])) for s in doc['solids']), tuple(
        (p['name'], tuple(p['pos']), p['yaw']) for p in doc['points'])


def around(v, yaw):
    s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    return v[0]*c+v[2]*s, v[1], v[2]*c-v[0]*s


def place(east, north, yaw, x, z):
    """Where a piece's own (x, z) is on the site."""
    a = around((x, 0, z), yaw)
    return east+a[0], north+a[2]


class Box:
    """A turned box: middle (east, height, north), axes, halves."""
    __slots__ = 'c', 'a', 'h', 'lo', 'hi'

    def __init__(self, c, a, h):
        self.c, self.a, self.h = c, a, h
        r = [sum(abs(a[k][i])*h[k] for k in range(3)) for i in range(3)]
        self.lo, self.hi = [c[i]-r[i] for i in range(3)], [c[i]+r[i] for i in range(3)]

    def meets(self, o, slack):
        d = [o.c[i]-self.c[i] for i in range(3)]
        for i in range(3):
            if self.lo[i]+slack > o.hi[i] or o.lo[i]+slack > self.hi[i]:
                return False
        for n in (*self.a, *o.a):
            far = abs(sum(d[i]*n[i] for i in range(3)))+slack
            if far > sum(sum(abs(sum(x[i]*n[i] for i in range(3)))*h for x, h in zip(b.a, b.h)) for b in (self, o)):
                return False
        return True

    def off(self, *at):
        """How far a point is from it; 0 inside."""
        d = [a-c for a, c in zip(at, self.c)]
        return math.hypot(*(max(0, abs(sum(d[k]*x[k] for k in range(3)))-h) for x, h in zip(self.a, self.h)))


def upright(e, n, z0, z1, w, d, yaw=0.):
    s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    return Box((e, (z0+z1)/2, n), ((c, 0, -s), (0, 1, 0), (s, 0, c)), (w/2, (z1-z0)/2, d/2))


class Grid:
    def __init__(self, size=8.):
        self.size, self.cells = size, {}

    def _over(self, b):
        k = self.size
        for i in range(math.floor(b.lo[0]/k), math.floor(b.hi[0]/k)+1):
            for j in range(math.floor(b.lo[2]/k), math.floor(b.hi[2]/k)+1):
                yield i, j

    def add(self, b, tag):
        for c in self._over(b):
            self.cells.setdefault(c, []).append((b, tag))

    def hits(self, b, slack=.05, skip=()):
        seen = set()
        for c in self._over(b):
            for o, tag in self.cells.get(c, ()):
                if tag not in skip and id(o) not in seen:
                    seen.add(id(o))
                    if b.meets(o, slack):
                        yield o, tag


def network(id):
    """The ways of the network through a place, which its file does not have; a capital's file has them."""
    data = ROOT/'server/data/frontier'
    links = json.loads((data/'layouts.json').read_text(encoding='utf8')).get(id, {}).get('links', {})
    if id in ('C0', 'L0', 'A0'):
        return []
    kind = {frozenset((w['a'], w['b'])): w['type'] for w in json.loads((data/'world.json').read_text(encoding='utf8'))['edges']}
    kinds = {to: kind.get(frozenset((id, to))) for to in links}
    return [(kinds[to] or 'trail', {'road': 12, 'track': 7}.get(kinds[to], 2.5), [[*p, 0][:3] for p in pts]) for to, pts in links.items()]


class Site:
    def __init__(self, doc, name=''):
        self.doc, self.name = doc, name
        self.level = doc.get('level', [])
        self.roads = [(r.get('kind', 'road'), r['width'], r['points']) for r in doc.get('roads', [])]+network(name)
        self.people = [dict(p, height=p.get('height', self.ground(p['east'], p['north']))) for p in doc.get('people', [])]
        self.put = [dict(p, height=p.get('height', self.ground(p['east'], p['north']))) for p in doc.get('put', [])]
        self.grid = Grid()
        self.boxes = []
        for i, p in enumerate(self.put):
            mine = []
            for c, axes, h in piece(p['id'])[0]:
                q = around(c, p.get('yaw', 0))
                b = Box((p['east']+q[0], p['height']+q[1], p['north']+q[2]), tuple(around(a, p.get('yaw', 0)) for a in axes), h)
                mine.append(b)
                self.grid.add(b, i)
            self.boxes.append(mine)

    def ground(self, e, n):
        """How high the site says the ground is; the game's own is smoother."""
        for l in self.level:
            dx, dz = e-l['east'], n-l['north']
            s, c = math.sin(math.radians(l.get('yaw', 0))), math.cos(math.radians(l.get('yaw', 0)))
            if abs(dx*c-dz*s) <= l['width']/2 and abs(dx*s+dz*c) <= l['depth']/2:
                return l['height']
        best = None
        for _, w, pts in self.roads:
            for (ax, az, ah), (bx, bz, bh) in zip(pts, pts[1:]):
                l = (bx-ax)**2+(bz-az)**2
                t = max(0, min(1, ((e-ax)*(bx-ax)+(n-az)*(bz-az))/l)) if l else 0
                d = math.hypot(e-ax-(bx-ax)*t, n-az-(bz-az)*t)-w/2
                if d < 6 and (best is None or d < best[0]):
                    best = d, ah+(bh-ah)*t
        return best[1] if best else 0.

    def points(self, *kinds):
        for i, p in enumerate(self.put):
            for name, pos, yaw in piece(p['id'])[1]:
                if name.split('.')[0] in kinds:
                    q = around(pos, p.get('yaw', 0))
                    yield i, p, name, (p['east']+q[0], p['height']+q[1], p['north']+q[2]), (yaw+p.get('yaw', 0)) % 360


def spans(pts, every):
    """Places along a line with their heading: (east, north, height, yaw)."""
    for (ax, az, ah), (bx, bz, bh) in zip(pts, pts[1:]):
        l = math.hypot(bx-ax, bz-az)
        n = max(1, math.ceil(l/every))
        for i in range(n):
            t = (i+.5)/n
            yield ax+(bx-ax)*t, az+(bz-az)*t, ah+(bh-ah)*t, math.degrees(math.atan2(bx-ax, bz-az)), l/n


def check(site, zone=None, join=(), gates=()):
    """The problems of a layout. join: pairs of ids (without their first two words) that belong into each other.
    gates: where trucks come in, (east, north, yaw of driving out)."""
    out = []
    short = [p['id'].split('.', 1)[1].split('.', 1)[-1] for p in site.put]
    flat = {i for i, b in enumerate(site.boxes) if b and max(x.hi[1] for x in b)-site.put[i]['height'] < .2}
    where = lambda i: f"{short[i]} at {site.put[i]['east']:.1f}, {site.put[i]['north']:.1f}"
    told = set()
    for i, mine in enumerate(site.boxes):
        if i in flat:
            continue
        for b in mine:
            for _, k in site.grid.hits(b, .06, {i}):
                pair = tuple(sorted((short[i], short[k])))
                if k > i and k not in flat and (i, k) not in told and pair not in join:
                    told.add((i, k))
                    out.append(f'{where(i)} stands in {where(k)}')
    for i, p, name, (e, h, n), yaw in site.points('door', 'bay'):
        s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
        if name.startswith('door'):
            box = upright(e+1.5*s, n+1.5*c, h+.45, h+2.3, 1.3, 2.6, yaw)
        else:
            box = upright(e+10*s, n+10*c, h+.45, h+3.6, 4.4, 12, yaw)
        for _, k in site.grid.hits(box, .02, {i}|flat):
            out.append(f'{name} of {where(i)} is shut off by {where(k)}')
            break
    for p in site.people:                     # nobody in a wall or a crate, where they stand and where they go
        for e, n, h in ((p['east'], p['north'], p['height']), *((*q, p['height'])[:3] for q in p.get('route', ()))):
            hit = next((k for b, k in site.grid.hits(upright(e, n, h+.45, h+1.6, .44, .44), 0) if b.off(e, h+1, n) < .22), None)
            if hit is not None:
                out.append(f"{p['def']} at {e:.1f}, {n:.1f} stands in {where(hit)}")
    # Where pads of two heights overlap, the generator makes the ground between them: a slope, as beside a ramp or a
    # house on a hill. Wrong it is only where a floor then lies under the ground, or hangs over it.
    pads = [upright(l['east'], l['north'], -1, 1, l['width'], l['depth'], l.get('yaw', 0)) for l in site.level]
    yard = Grid(30)
    for i, b in enumerate(pads):
        yard.add(b, i)
    for i, p in enumerate(site.put):
        floor = p['height']+FLOOR
        for b in site.boxes[i]:
            if i in told or i in flat or abs(b.hi[1]-floor) > .06 or b.hi[0]-b.lo[0] < 3 or b.hi[2]-b.lo[2] < 3:
                continue
            for u, v in ((u/4, v/4) for u in range(-4, 5) for v in range(-4, 5)):
                e, n = (b.c[k]+.98*u*b.h[0]*b.a[0][k]+.98*v*b.h[2]*b.a[2][k] for k in (0, 2))
                there = {site.level[k]['height'] for _, k in yard.hits(upright(e, n, -1, 1, .02, .02), 0)}
                mid = sum(there)/len(there) if there else floor
                if len(there) > 1 and not floor-1.5 < mid < floor+.05:
                    told.add(i)
                    out.append(f'pads of {" and ".join(map(str, sorted(there)))} m overlap under {where(i)}: the ground there is {mid-floor:+.1f} m from its floor')
                    break
    bridges = {i for i, s in enumerate(short) if 'bridge' in s or 'checkpoint' in s}
    for kind, w, pts in site.roads:
        tall = 2.2 if w < 5 else 4.6
        for e, n, h, yaw, l in spans(pts, 3):
            for b, k in site.grid.hits(upright(e, n, h+.5, h+tall, w-.3, l, yaw), .02, flat|bridges):
                if short[k] != 'steps' and (k, 'r') not in told:
                    told.add((k, 'r'))
                    out.append(f'{where(k)} stands on a {kind}')
    for what, e, n, r in zone or ():
        for b, k in site.grid.hits(upright(e, n, site.ground(e, n)+.4, site.ground(e, n)+2, 2*r, 2*r), .02, flat):
            out.append(f'{where(k)} stands where the zone has {what}')
            break
    if gates:
        free = drivable(site, flat, bridges)
        for i, p, name, (e, h, n), yaw in site.points('bay'):
            got = drive(free, (e, n, yaw), gates)
            if not got:
                out.append(f'no truck gets to {name} of {where(i)}')
    return out


def drivable(site, flat, bridges):
    """A test for a truck's pose: on a road, a pad or a deck, and clear of everything."""
    seen = {}

    def ground(e, n):
        key = round(e), round(n)
        if key not in seen:
            ok = any(abs((e-l['east'])*math.cos(math.radians(l.get('yaw', 0)))-(n-l['north'])*math.sin(math.radians(l.get('yaw', 0)))) <= l['width']/2+.5 and
                     abs((e-l['east'])*math.sin(math.radians(l.get('yaw', 0)))+(n-l['north'])*math.cos(math.radians(l.get('yaw', 0)))) <= l['depth']/2+.5 for l in site.level)
            for _, w, pts in site.roads:
                if ok:
                    break
                for (ax, az, _h), (bx, bz, _k) in zip(pts, pts[1:]):
                    l = (bx-ax)**2+(bz-az)**2
                    t = max(0, min(1, ((e-ax)*(bx-ax)+(n-az)*(bz-az))/l)) if l else 0
                    if w >= 5 and math.hypot(e-ax-(bx-ax)*t, n-az-(bz-az)*t) <= w/2+.3:
                        ok = True
                        break
            seen[key] = site.ground(e, n) if ok else None
        return seen[key]

    def free(e, n, yaw):
        h = ground(e, n)
        if h is None:
            return False
        s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
        for f in (3.6, -3.6):
            for r in (1.3, -1.3):
                if ground(e+f*s+r*c, n+f*c-r*s) is None:
                    return False
        return next(site.grid.hits(upright(e, n, h+.75, h+TRUCK[2], TRUCK[1], TRUCK[0], yaw), .02, flat), None) is None
    return free


def drive(free, start, gates, step=2.5, limit=60000):
    """Forward from a bay to one of the gates, in arcs of 10 m or more; backing up where it must."""
    import heapq
    turn = math.degrees(step/TURN)
    aim = lambda e, n: min(math.hypot(e-g[0], n-g[1]) for g in gates)
    todo, been = [(aim(*start[:2]), 0, start)], set()
    while todo and len(been) < limit:
        _, cost, (e, n, yaw) = heapq.heappop(todo)
        key = round(e/1.6), round(n/1.6), round(yaw/12) % 30
        if key in been:
            continue
        been.add(key)
        if aim(e, n) < 6:
            return cost
        for way in (1, -1):
            for bend in (0, turn, -turn):
                mid = math.radians(yaw+way*bend/2)
                q = e+way*step*math.sin(mid), n+way*step*math.cos(mid), (yaw+way*bend) % 360
                if free(*q):
                    c = cost+step*(1 if way > 0 else 3)+abs(bend)*.02
                    heapq.heappush(todo, (c+aim(q[0], q[1])*1.4, c, q))
    return None


def zone_things(name):
    """What the live zone keeps at the place: (what, east, north, radius)."""
    doc = json.loads((ROOT/f'server/data/frontier/zones/{name}.json').read_text(encoding='utf8'))
    for x in doc['entities']:
        yield x.get('def') or x.get('type'), x['pos'][0], x['pos'][2], .6
        line = [(q[0], q[2], 0) for q in [x['pos'], *x.get('route', [])]]
        for e, n, *_ in spans(line, 1.5):
            yield 'the route of '+str(x.get('def')), e, n, .5


def write(id, doc):
    """One row to a line, so that a change reads well."""
    SITES.mkdir(parents=True, exist_ok=True)
    parts = []
    for k, v in doc.items():
        if isinstance(v, list):
            parts.append(f' "{k}": [\n'+',\n'.join('  '+json.dumps(r, ensure_ascii=False) for r in v)+'\n ]')
        else:
            parts.append(f' "{k}": '+json.dumps(v, ensure_ascii=False))
    (SITES/f'{id}.json').write_text('{\n'+',\n'.join(parts)+'\n}\n', encoding='utf8')


if __name__ == '__main__':
    bad = 0
    for key in sys.argv[1:]:
        doc = json.loads((SITES/f'{key}.json').read_text(encoding='utf8'))
        found = check(Site(doc, key), list(zone_things(doc['zone'])) if 'zone' in doc else (), {tuple(sorted(p)) for p in doc.get('join', [])}, [tuple(g) for g in doc.get('gates', [])])
        for p in found:
            print(f'FAIL {key}: {p}')
        print(f"{key}: {len(doc['put'])} pieces, {len(found)} problem(s)")
        bad += len(found)
    sys.exit(bool(bad))
