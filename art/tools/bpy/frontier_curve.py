"""Curved buildings on top of frontier_kit: an outline of short straight sides, so that what is drawn
and what stops a body are the same planes, and what is built on it: walls with openings, projecting
bands, floors with holes, vaults.

Axes and `turn` as in frontier_kit: +Y is the front, turn is clockwise from above, 0 = +Y.
An outline runs counter-clockwise seen from above, so that its outside is on the right.
"""
import math

import frontier_kit as fk
import station_kit as sk
from frontier_sprigs import CELLS
from mathutils import Vector
from mathutils.geometry import tessellate_polygon


def _index(c):
    return list(sk.materials).index(c)


def _layers():
    bm = sk.bm
    return (bm.loops.layers.uv.get('metres') or bm.loops.layers.uv.new('metres'),
            bm.faces.layers.int.get('laid') or bm.faces.layers.int.new('laid'))


def face(pts, c, out=None, smooth=False, uv=None):
    """One face, turned to look about where `out` does. uv: where its corners lie on the sheet, in metres."""
    pts = [Vector(p) for p in pts]
    own, laid = _layers()
    f = sk.bm.faces.new([sk.bm.verts.new(p) for p in pts])
    if uv:
        f[laid] = 1
        for l, q in zip(f.loops, uv):
            l[own].uv = q
    f.normal_update()
    if out is not None and f.normal.dot(Vector(out)) < 0:
        f.normal_flip()
    f.material_index = _index(c)
    f.smooth = smooth
    return f


def loft(rings, colors, closed=True, smooth=True, flip=False, start=0., over=False, level=False):
    """Rings of points, each above or inside the one before; colors one, or one for each step.
    The sheet runs along the ring and up from `start`; with over, up along the ring, as on a vault;
    with level, by its height, so that joints lie level on a shell with a curved edge."""
    own, laid = _layers()
    rows = [[sk.bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rows[0])
    m = n if closed else n-1
    along = [0.]
    for i in range(m):
        along.append(along[-1]+max((Vector(r[(i+1) % n])-Vector(r[i])).length for r in rings))
    up = [start]
    for a, b in zip(rings, rings[1:]):
        up.append(up[-1]+(Vector(b[0])-Vector(a[0])).length)
    for j, (a, b) in enumerate(zip(rows, rows[1:])):
        c = colors if isinstance(colors, str) else colors[j]
        if c is None:
            continue
        for i in range(m):
            k = (i+1) % n
            f = sk.bm.faces.new([a[i], a[k], b[k], b[i]])
            f[laid] = 1
            for l, q in zip(f.loops, ((along[i], up[j]), (along[i+1], up[j]), (along[i+1], up[j+1]), (along[i], up[j+1]))):
                l[own].uv = (q[0], l.vert.co.z) if level else q[::-1] if over else q
            if flip:
                f.normal_flip()
            f.material_index = _index(c)
            f.smooth = smooth


def card(foot, up, across, cell, c, bend=0., lit=None, flat=False):
    """A sprig from frontier_sprigs: its stem at foot, up and across are its height and width as vectors.
    bend: how far its tip hangs, as a part of its height. lit: which way it is lit from.
    flat: it hangs on a wall, seen from where up x across points away."""
    foot, up, across = Vector(foot), Vector(up), Vector(across)
    own, laid = _layers()
    look = sk.bm.verts.layers.float_vector.get('look') or sk.bm.verts.layers.float_vector.new('look')
    u0, v0, u1, v1 = CELLS[cell]
    n = 2 if bend else 1
    rows = []
    for i in range(n+1):
        q = i/n
        m = foot+up*q-Vector((0, 0, bend*up.length*q*q))
        rows.append([(m-across/2, (u0, v0+(v1-v0)*q)), (m+across/2, (u1, v0+(v1-v0)*q))])
    for back in ((0,) if flat else (0, 1)):                              # two faces, each lit the same: one drawn from both sides turns its light over
        vs = [[sk.bm.verts.new(p) for p, _ in r] for r in rows]
        for r in vs:
            for v in r:
                v[look] = Vector(lit or (0, 0, 1)).normalized()
        for i in range(n):
            corner = [(vs[j][k], rows[j][k][1]) for j, k in ((i, 0), (i, 1), (i+1, 1), (i+1, 0))]
            if back:
                corner.reverse()
            f = sk.bm.faces.new([v for v, _ in corner])
            f[laid] = 1
            for l, (_, q) in zip(f.loops, corner):
                l[own].uv = q
            f.material_index = _index(c)


# Outlines.

def arc(x, y, r, a, b, chord=2.2):
    """Points from angle a to b in degrees, counter-clockwise from +X, or back when b < a."""
    n = max(1, round(abs(math.radians(b-a))*r/chord))
    return [(x+r*math.cos(math.radians(a+(b-a)*i/n)), y+r*math.sin(math.radians(a+(b-a)*i/n))) for i in range(n+1)]


def round_rect(x, y, w, d, r, chord=1.6):
    r = min(r, w/2-.01, d/2-.01)
    out = []
    for sx, sy, a in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        out += arc(x+sx*(w/2-r), y+sy*(d/2-r), r, a, a+90, chord)
    return out


def rect(x, y, w, d):
    return [(x-w/2, y-d/2), (x+w/2, y-d/2), (x+w/2, y+d/2), (x-w/2, y+d/2)]


def round_(x, y, r, n=24, turn=0):
    return [(x+r*math.cos(math.tau*i/n+turn), y+r*math.sin(math.tau*i/n+turn)) for i in range(n)]


def crescent(x, y, r0, r1, a, b, round0=True, round1=True, chord=2.4):
    """A piece of a ring from angle a to b, with round or straight ends."""
    mid, half = (r0+r1)/2, (r1-r0)/2
    out = arc(x, y, r1, a, b, chord)
    if round1:
        t = math.radians(b)
        out += arc(x+mid*math.cos(t), y+mid*math.sin(t), half, b, b+180, 1.9)[1:-1]
    out += arc(x, y, r0, b, a, chord*max(.55, r0/r1))
    if round0:
        t = math.radians(a)
        out += arc(x+mid*math.cos(t), y+mid*math.sin(t), half, a+180, a+360, 1.9)[1:-1]
    return out


def along(path, width, round_ends=True, chord=2.2):
    """An outline of even width round a path, for S curves."""
    p = [Vector(q) for q in path]
    left, right = [], []
    for i, q in enumerate(p):
        t = (p[min(i+1, len(p)-1)]-p[max(i-1, 0)]).normalized()
        n = Vector((t.y, -t.x))
        right.append(q+n*width/2)
        left.append(q-n*width/2)
    def end(q, t):
        a = math.degrees(math.atan2(-t.x, t.y))
        return arc(q.x, q.y, width/2, a, a+180, chord)[1:-1] if round_ends else []
    t1, t0 = (p[-1]-p[-2]).normalized(), (p[0]-p[1]).normalized()
    out = [tuple(q) for q in right] + end(p[-1], Vector((-t1.x, -t1.y))*-1) + [tuple(q) for q in reversed(left)] + end(p[0], t0)
    return out


def clip(poly, nx, ny, d):
    """What of an outline lies where x*nx+y*ny is at least d."""
    out = []
    for a, b in zip(poly, poly[1:]+poly[:1]):
        p, q = a[0]*nx+a[1]*ny-d, b[0]*nx+b[1]*ny-d
        if p >= 0:
            out.append(a)
        if (p >= 0) != (q >= 0) and abs(p) > 1e-6 and abs(q) > 1e-6:
            t = p/(p-q)
            out.append((a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t))
    return out


def bezier(a, b, c, d, n=10):
    a, b, c, d = map(Vector, (a, b, c, d))
    return [tuple(a*(1-t)**3+b*3*t*(1-t)**2+c*3*t*t*(1-t)+d*t**3) for t in (i/n for i in range(n+1))]


def grow(poly, d):
    """The outline moved outward by d (inward when negative), corners mitred."""
    n, out = len(poly), []
    for i in range(n):
        a, b, c = (Vector(poly[j % n]) for j in (i-1, i, i+1))
        u, v = (b-a).normalized(), (c-b).normalized()
        p, q = Vector((u.y, -u.x)), Vector((v.y, -v.x))
        m = p+q
        m /= max(.35, m.dot(p))
        out.append(tuple(b+m*d))
    return out


def inside(poly, x, y):
    hit = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:]+poly[:1]):
        if (ay > y) != (by > y) and x < (bx-ax)*(y-ay)/(by-ay)+ax:
            hit = not hit
    return hit


def nearest(poly, x, y, closed=True):
    """How far along the outline its nearest place to a point is."""
    best, at, s = 1e9, 0, 0
    for a, b in zip(poly, poly[1:]+(poly[:1] if closed else [])):
        a, b = Vector(a), Vector(b)
        length = (b-a).length
        t = max(0, min(1, (Vector((x, y))-a).dot(b-a)/length**2)) if length else 0
        d = (a+(b-a)*t-Vector((x, y))).length
        if d < best-1e-6:
            best, at = d, s+t*length
        s += length
    return at


def length(poly):
    return sum((Vector(b)-Vector(a)).length for a, b in zip(poly, poly[1:]+poly[:1]))


# Surfaces on an outline.

def skirt(poly, profile, colors, part=None, smooth=True, start=0.):
    """Bands round an outline: profile is (how far out, height) from the bottom up.
    part (from, to in metres along the outline) draws only that much of it."""
    rings = [[(x, y, z) for x, y in grow(poly, d)] for d, z in profile]
    if part is None:
        loft(rings, colors, smooth=smooth, start=start)
        return
    total, s = length(poly), 0
    a, b = part
    marks = []
    for i, (p, q) in enumerate(zip(poly, poly[1:]+poly[:1])):
        l = (Vector(q)-Vector(p)).length
        for turn in (-total, 0, total):
            lo, hi = max(a, s+turn), min(b, s+l+turn)
            if hi-lo > .01:
                marks.append((lo, i, (lo-s-turn)/l, (hi-s-turn)/l))
        s += l
    marks.sort()
    n = len(poly)
    strip = [[] for _ in rings]
    for k, (_, i, u, v) in enumerate(marks):
        for ring, row in zip(rings, strip):
            p, q = Vector(ring[i]), Vector(ring[(i+1) % n])
            if k == 0:
                row.append(p.lerp(q, u))
            row.append(p.lerp(q, v))
    loft(strip, colors, closed=False, smooth=smooth, start=start)


def cap(poly, z, c, up=True, holes=()):
    """A flat face over an outline, with holes."""
    loops = [[Vector((x, y, 0)) for x, y in poly]]+[[Vector((x, y, 0)) for x, y in h] for h in holes]
    flat = [p for l in loops for p in l]
    verts = [sk.bm.verts.new((p.x, p.y, z)) for p in flat]
    for tri in tessellate_polygon(loops):
        try:
            f = sk.bm.faces.new([verts[i] for i in tri])
        except ValueError:
            continue
        f.normal_update()
        if (f.normal.z > 0) != up:
            f.normal_flip()
        f.material_index = _index(c)


def lay(poly, z0, z1, holes=(), turn=0., ease=.6):
    """The boxes under a floor of any outline, cut round its holes: rows across it, joined where their
    ends differ by less than `ease` (a wall stands on the edge). Holes: (x, y, w, d), turned by turn."""
    best = None
    for t in ([turn] if holes else range(0, 180, 15)):
        got = _rows(poly, holes, t, ease)
        if best is None or len(got) < len(best[0]):
            best = got, t
    a = math.radians(best[1])
    c, s = math.cos(a), math.sin(a)
    for x0, x1, y0, y1 in best[0]:
        x, y = (x0+x1)/2, (y0+y1)/2
        if x1-x0 > .05 and y1-y0 > .05:
            fk.solid(x*c+y*s, y*c-x*s, (z0+z1)/2, x1-x0, y1-y0, z1-z0, best[1])


def _rows(poly, holes, turn, ease, step=.25):
    a = math.radians(turn)
    c, s = math.cos(a), math.sin(a)
    flat = [(x*c-y*s, y*c+x*s) for x, y in poly]
    cut = [(h[0]*c-h[1]*s, h[1]*c+h[0]*s, h[2], h[3]) for h in holes]
    y0, y1 = min(p[1] for p in flat), max(p[1] for p in flat)
    n = max(1, round((y1-y0)/step))
    ys = sorted({y0+(y1-y0)*i/n for i in range(n+1)} | {v for h in cut for v in (h[1]-h[3]/2, h[1]+h[3]/2) if y0 < v < y1})
    ys = [y for i, y in enumerate(ys) if i == 0 or y-ys[i-1] > 1e-4]
    done, open_ = [], []
    for lo, hi in zip(ys, ys[1:]):
        y = (lo+hi)/2
        xs = sorted((bx-ax)*(y-ay)/(by-ay)+ax for (ax, ay), (bx, by) in zip(flat, flat[1:]+flat[:1]) if (ay > y) != (by > y))
        runs = [[p, q] for p, q in zip(xs[::2], xs[1::2])]
        for hx, hy, hw, hd in cut:
            if abs(y-hy) < hd/2:
                runs = [r for p, q in runs for r in ([p, min(q, hx-hw/2)], [max(p, hx+hw/2), q]) if r[1]-r[0] > .02]
        keep = []
        for r in open_:
            fit = next((q for q in runs if abs(q[0]-r[0]) < ease and abs(q[1]-r[1]) < ease and abs(q[0]-r[4]) < ease and abs(q[1]-r[5]) < ease), None)
            if fit:
                runs.remove(fit)
                keep.append([min(r[0], fit[0]), max(r[1], fit[1]), r[2], hi, max(r[4], fit[0]), min(r[5], fit[1])])
            else:
                done.append(r[:4])
        open_ = keep+[[p, q, lo, hi, p, q] for p, q in runs]
    return done+[r[:4] for r in open_]


def turned(x, y, w, d, turn=0.):
    a = math.radians(turn)
    c, s = math.cos(a), math.sin(a)
    return [(x+p*c+q*s, y+q*c-p*s) for p, q in rect(0, 0, w, d)]


def floor(poly, z, thick, top, under=None, edge=None, holes=(), turn=0., hard=True):
    """A floor whose top is at z. holes: rectangles (x, y, w, d), all turned by turn."""
    cut = [turned(*h, turn) for h in holes]
    if top:
        cap(poly, z, top, True, cut)
    if under:
        cap(poly, z-thick, under, False, cut)
    if edge:
        loft([[(x, y, z-thick) for x, y in poly], [(x, y, z) for x, y in poly]], edge, smooth=False)
    for h in cut:
        loft([[(x, y, z) for x, y in h], [(x, y, z-thick) for x, y in h]], edge or under or top, smooth=False)
    if hard:
        lay(poly, z-thick, z, holes, turn)


class Opening:
    """A gap in a wall: at the place of the outline nearest to (x, y), w wide, from z0 to z1.
    kind: 'gap' (a door, a bay), 'open' (a window without glass), 'glass'."""
    def __init__(self, x, y, w, z0, z1, kind='gap'):
        self.x, self.y, self.w, self.z0, self.z1, self.kind = x, y, w, z0, z1, kind


def wall(poly, z0, z1, thick, outer, inner=None, openings=(), glass=None, frame=None, closed=True, hard=True, pitch=2., smooth=True):
    """A wall on an outline, which is its outer face; on a path (its right side) when not closed."""
    pts = [Vector(p) for p in poly]
    inner = inner or outer
    if closed:
        ins = [Vector(p) for p in grow(poly, -thick)]
        sides, inner_sides = list(zip(pts, pts[1:]+pts[:1])), list(zip(ins, ins[1:]+ins[:1]))
    else:
        def left(a, b):
            n = (b-a).normalized()
            return Vector((-n.y, n.x))*thick
        mids = [pts[0]+left(pts[0], pts[1])]
        for a, b, c in zip(pts, pts[1:], pts[2:]):
            m = left(a, b)+left(b, c)
            mids.append(b+m*(thick**2/max(.3*thick**2, m.dot(left(a, b)))))
        mids.append(pts[-1]+left(pts[-2], pts[-1]))
        sides, inner_sides = list(zip(pts, pts[1:])), list(zip(mids, mids[1:]))
    total = sum((b-a).length for a, b in sides)
    spans = [(nearest(poly, o.x, o.y, closed)-o.w/2+turn, nearest(poly, o.x, o.y, closed)+o.w/2+turn, o)
             for o in openings for turn in ((-total, 0, total) if closed else (0,))]
    s, blocks = 0, []
    for (a, b), (ia, ib) in zip(sides, inner_sides):
        l = (b-a).length
        if l < 1e-4:
            continue
        cuts = sorted({0., l}|{v for lo, hi, _ in spans for v in (lo-s, hi-s) if .01 < v < l-.01})
        out = Vector((b.y-a.y, a.x-b.x, 0)).normalized()
        turn = math.degrees(math.atan2(out.x, out.y))
        stop = []
        for u, v in zip(cuts, cuts[1:]):
            mid = s+(u+v)/2
            here = sorted((o for lo, hi, o in spans if lo-.005 < mid < hi+.005), key=lambda o: o.z0)
            p, q, ip, iq = a.lerp(b, u/l), a.lerp(b, v/l), ia.lerp(ib, u/l), ia.lerp(ib, v/l)
            level, parts, hold = z0, [], []
            for o in here:
                if o.z0 > level+.01:
                    parts.append((level, o.z0))
                level = max(level, o.z1)
            if level < z1-.01:
                parts.append((level, z1))
            for k0, k1 in sorted(parts+[(o.z0, o.z1) for o in here if o.kind == 'glass']):
                if hold and abs(hold[-1][1]-k0) < .011:
                    hold[-1][1] = k1
                else:
                    hold.append([k0, k1])
            for k0, k1 in hold:
                if stop and abs(stop[-1][1]-u) < 1e-4 and stop[-1][2:] == [k0, k1]:
                    stop[-1][1] = v
                else:
                    stop.append([u, v, k0, k1])
            across = ((s+u, s+v, s+v, s+u))
            for k0, k1 in parts:
                uv = list(zip(across, (k0, k0, k1, k1)))
                face([(*p, k0), (*q, k0), (*q, k1), (*p, k1)], outer, out, uv=uv)
                face([(*ip, k0), (*iq, k0), (*iq, k1), (*ip, k1)], inner, -out, uv=uv)
                if k0 > z0+.01:
                    face([(*p, k0), (*q, k0), (*iq, k0), (*ip, k0)], outer, (0, 0, -1))
                if k1 < z1-.01:
                    face([(*p, k1), (*q, k1), (*iq, k1), (*ip, k1)], outer, (0, 0, 1))
            for o in here:
                if o.kind == 'glass' and glass:
                    g = out.xy*(-thick*.55)
                    face([(*(p+g), o.z0), (*(q+g), o.z0), (*(q+g), o.z1), (*(p+g), o.z1)], glass, out)
        if hard:
            blocks += [[[a.lerp(b, u/l)-out.xy*thick/2, a.lerp(b, v/l)-out.xy*thick/2], k0, k1] for u, v, k0, k1 in stop]
        for lo, hi, o in spans:
            for v, sign in ((lo-s, 1), (hi-s, -1)):
                if -.005 <= v < l-.005 and hi-lo < total-.1:
                    p, ip = a.lerp(b, v/l), ia.lerp(ib, v/l)
                    face([(*p, o.z0), (*ip, o.z0), (*ip, o.z1), (*p, o.z1)], frame or outer, (b-a).normalized().to_3d()*sign)
            if o.kind != 'gap' and frame:
                with fk.fine():
                    n = max(1, round(o.w/pitch))
                    for i in range(0 if hi-lo > total-.1 else 1, n):
                        v = lo+(hi-lo)*i/n-s
                        if 0 <= v < l:
                            p = a.lerp(b, v/l)-out.xy*thick*.35
                            fk.box(p.x, p.y, (o.z0+o.z1)/2, .08, .14, o.z1-o.z0, frame, turn)
        s += l
    _straighten(blocks, thick)


def _straighten(blocks, thick, slack=.09):
    """The boxes of a curved wall: sides in a row are one box while they stay within slack of it."""
    whole = []
    for line, k0, k1 in blocks:
        for w in whole:
            if w[1:] == [k0, k1] and (w[0][-1]-line[0]).length < thick*.5:
                p, q = w[0][0], line[-1]
                t = (q-p).normalized()
                if all(abs((m-p).cross(t)) < slack for m in w[0]+line) and t.dot((w[0][-1]-p).normalized()) > .8:
                    w[0] += line
                    break
        else:
            whole.append([list(line), k0, k1])
    for line, k0, k1 in whole:
        p, q = line[0], line[-1]
        t, m = (q-p).normalized(), (p+q)/2
        fk.solid(m.x, m.y, (k0+k1)/2, (q-p).length+.1, thick, k1-k0, math.degrees(math.atan2(t.y, -t.x)))


def ribbon(poly, z0, z1, gaps=(), kind='glass', pier=.6, least=1.2, margin=.35):
    """Windows all round between the gaps (openings) given."""
    total = length(poly)
    taken = sorted(((nearest(poly, o.x, o.y)-o.w/2-margin) % total, o.w+2*margin) for o in gaps)
    if not taken:
        x, y = poly[0]
        got = Opening(x, y, total-.02, z0, z1, kind)
        return [got]
    out = []
    for i, (s, w) in enumerate(taken):
        start = s+w
        end = taken[(i+1) % len(taken)][0]
        while end < start-1e-6 or (len(taken) == 1 and end <= start):
            end += total
        wide = end-start-2*pier*0
        if wide >= least:
            x, y = at(poly, start+wide/2)
            out.append(Opening(x, y, wide, z0, z1, kind))
    return out


def at(poly, s):
    """The place s metres along an outline."""
    s %= length(poly)
    for a, b in zip(poly, poly[1:]+poly[:1]):
        l = (Vector(b)-Vector(a)).length
        if s <= l and l:
            return tuple(Vector(a).lerp(Vector(b), s/l))
        s -= l
    return poly[0]


def heading(poly, s):
    """Which way the outline looks out s metres along."""
    a, b = Vector(at(poly, s-.05)), Vector(at(poly, s+.05))
    t = (b-a).normalized()
    return t.y, -t.x


# Vaults.

def vault(x, y0, y1, r, z, c, squash=1., n=14, step=0, a=0, b=180, thick=0, inner=None):
    """A barrel along Y over (x, z), its outside; with thick its inside too."""
    ys = [y0, y1] if not step else [y0+(y1-y0)*i/max(1, round((y1-y0)/step)) for i in range(max(1, round((y1-y0)/step))+1)]
    def ring(yy, q):
        return [(x+q*math.cos(math.radians(a+(b-a)*i/n)), yy, z+q*squash*math.sin(math.radians(a+(b-a)*i/n))) for i in range(n+1)]
    loft([ring(v, r) for v in ys], c, closed=False, flip=True, over=True)
    if thick:
        loft([ring(v, r-thick) for v in ys], inner or c, closed=False, over=True)
        for v, s in ((y0, 1), (y1, -1)):
            loft([ring(v, r-thick), ring(v, r)], c, closed=False, smooth=False, flip=s > 0)
