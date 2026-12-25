#!/usr/bin/env python3
"""The data of the 5 km Contested Frontier (docs/FRONTIER.md) from its design (docs/visual/frontier).

    python tools/gen_frontier.py        writes server/data/frontier
    python tools/gen_frontier.py check  says whether what is there is what it would write

What people lay out by hand, sites/<ID>.json, is not touched.
"""
import json
import math
import sys
from pathlib import Path

import gen_worlds

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT/'docs/visual/frontier'
OUT = ROOT/'server/data/frontier'
RADIUS = 5000

# How high the ground is at a site, metres over the sea: the shape of the land between comes after it.
# The bridge at Stillwater is 6 m over a lake that stands at 14; the zero of Spindle is the floor of its wash, and
# of Reed Gate its water.
HEIGHT = dict(C0=9, C1=46, C2=38, C3=6, C4=7, C5=24, C6=22, C7=9, C8=96, C9=17, C10=22,
              X0=168, X1=20, X2=74, L0=58, L1=92, L2=104, L3=66, L4=30, L5=64, L6=70, L7=62, L8=128, L9=44, L10=74,
              Y0=118, Y1=26, Y2=20, A0=52, A1=84, A2=88, A3=6, A4=16, A5=58, A6=40, A7=24, A8=112, A9=62, A10=16,
              Z0=132, Z1=4, Z2=4)


def read(p):
    return json.loads(Path(p).read_text(encoding='utf8'))


def world():
    w = read(ART/'world.json')
    nodes = [dict(id=n['id'], name=n['name'], type=n['type'], owner=n['owner'] or '', lon=n['lon'], lat=n['lat'],
                  height=HEIGHT[n['id']]) for n in w['nodes'] if n['type'] != 'station']
    edges = [dict(a=e['a'], b=e['b'], type=e['type']) for e in w['edges'] if e['type'] != 'shuttle']
    sites = [dict(id=s['id'], type=s['type'], lon=s['lon'], lat=s['lat'], via=s['via'], access=s['access'], label=s.get('label') or '')
             for s in w['sites']]
    return dict(nodes=nodes, edges=edges, sites=sites)


def layouts():
    out = {}
    for part in ('approaches', 'towns', 'posts', 'crossings'):
        for id, l in read(ART/part/'layouts.json').items():
            row = dict(span=l['span'], pads=l['pads'], links=l['links'], lanes=l['lanes'])
            if part == 'crossings':
                row['heights'] = True  # the third number of a link is its height, and the last of a pad its floor
            out[id] = row
    x = read(ART/'stillwater/site.json')
    r = x['routes']
    out['X1'] = dict(span=640, banks=x['banks'], blades=x['blades'], bridge=[-75, 75], apron=x['apron'],
                     pads=[[s[0], s[1], s[2], s[3], s[4], s[5]] for s in x['structures']],
                     links={'C10': r['Buoy']+[[0, 0]], 'L9': r['Hearth'][::-1]+[[0, 0]], 'X0': r['Icehook'][::-1]},
                     lanes=[[8]+r['Freight'], [2.5]+r['WestSteps'], [2.5]+r['EastSteps'], [2.5]+r['Shore']])
    # The through road of a capital leaves its sheet at both ends; the names are of the plan.
    ends = dict(C=('C5', 'C6', 'C8', None), L=('L5', 'L6', None, 'L7'), A=('A5', 'A6', 'A8', 'A7'))
    for k, d in read(ART/'capitals/districts.json').items():
        west, east, north, south = ends[k]
        road, trail = d['road'], d['trail']
        links = {west: [p for p in road if p[0] <= -131]+[[-131, 0]], east: [p for p in road[::-1] if p[0] >= 131]+[[131, 0]]}
        if north:
            links[north] = [p for p in sorted(trail, key=lambda p: -p[1]) if p[1] > 0]
        if south:
            links[south] = [p for p in sorted(trail, key=lambda p: p[1]) if p[1] < 0]
        loop = [[round(131*math.sin(math.tau*i/32), 2), round(131*math.cos(math.tau*i/32), 2)] for i in range(33)]
        out[k+'0'] = dict(span=760, pads=[b[:5]+[8] for b in d['blocks']], links=links, lanes=[[13]+loop], bank=d['bank'],
                          bridge=[d['spanBox'][0]-d['spanBox'][2]/2, d['spanBox'][0]+d['spanBox'][2]/2])
    return out


def system():
    s = read(ROOT/'server/data/haven/system.json')
    k = (RADIUS+1000)/3500
    for p in s['places']:
        if p['id'] != 'conflict':
            continue
        p.update(id='frontier', radius=RADIUS, enter=RADIUS+1250, leave=RADIUS+1350)
        for st in p['stations']:
            st['pos'] = [round(c*k, 4) for c in st['pos']]
    for f in s['ferries']:
        if f.get('place') == 'conflict':
            f['place'] = 'frontier'
    return s


def build():
    old = {k.split('/', 1)[1]: json.loads(v) for k, v in gen_worlds.build().items() if k.startswith('conflict/')}
    old['planets.json'] = dict(default='frontier', planets=[dict(id='frontier', name='Contested Frontier', radius=RADIUS, seed=50543)])
    for h in old['wildlife.json']['herds']:  # as far from the landing as they are on the small one
        x, _, z = [c/h['origin_dir'][1]*2500/RADIUS for c in h['origin_dir']]
        n = math.hypot(x, 1, z)
        h['origin_dir'] = [round(x/n, 9), round(1/n, 9), round(z/n, 9)]
        h['id'] = h['id'].replace('conflict', 'frontier')
    out = {**old, 'system.json': system(), 'world.json': world(), 'layouts.json': layouts()}
    return {k: gen_worlds.text(v)+'\n' for k, v in out.items()}


if __name__ == '__main__':
    files = build()
    if sys.argv[1:] == ['check']:
        stale = [k for k, v in files.items() if not (OUT/k).exists() or (OUT/k).read_text(encoding='utf8') != v]
        sys.exit('stale, run tools/gen_frontier.py: '+', '.join(stale) if stale else 0)
    for k, v in files.items():
        (OUT/k).parent.mkdir(parents=True, exist_ok=True)
        (OUT/k).write_text(v, encoding='utf8', newline='\n')
        print(k, len(v), 'bytes')
