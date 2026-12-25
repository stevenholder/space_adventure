"""The trees, rocks and ground cover of the Contested Frontier (docs/FRONTIER.md, art/README.md
"The frontier's nature"): art/nature/*.glb and the sheets they share, art/tex/flora_*.

Blender 4.5 -b -t 6 --python art/tools/bpy/frontier_flora.py -- [tex] [far] [make] [ID ...]
  tex   the leaf atlases (modelled leaf by leaf, lit by a white sky, seen from above) and the bark
  far   the impostors: every tree from the front and the side into one atlas
  make  the models and their manifest rows. Nothing named: all three, for everything.
  look OUT.jpg ID[*scale] ... [--lod 0,1,2] [--eye x,y,z --at x,y,z]   a picture, from the files

Metres, Blender's frame (Z up); write() turns it to the glb's Y up. A model is one glb with the
nodes lod0, lod1 and lod2. Leaves are cards whose normals point out of the crown. COLOR_0 is a
display value, as the client reads baked colours (AssetRegistry.LoadFile).
"""
import json
import math
import struct
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cycles_gpu import cycles_device

ART = Path(__file__).resolve().parents[2]
UP = np.array((0., 0, 1))


# ---- small mathematics ---------------------------------------------------------------------------

def vec(*a):
    return np.array(a, float)


def unit(v):
    v = np.asarray(v, float)
    return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def step(a, b, x):
    t = np.clip((np.asarray(x, float)-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def lerp(a, b, t):
    return a+(b-a)*t


def rgb(h):
    return np.array([int(h[i:i+2], 16)/255 for i in (0, 2, 4)])


def linear(c):
    c = np.asarray(c, float)
    return np.where(c <= .04045, c/12.92, ((np.maximum(c, 0)+.055)/1.055)**2.4)


def display(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c*12.92, 1.055*np.maximum(c, 1e-9)**(1/2.4)-.055)


def noise3(p, seed=0):
    """Gradient noise, about -1..1, at the points p; a large picture in six strips side by side."""
    p = np.asarray(p, np.float32)
    if p.ndim == 3 and len(p) >= 512:
        with ThreadPoolExecutor(6) as pool:
            return np.concatenate(list(pool.map(lambda q: noise_at(q, seed), np.array_split(p, 24))))
    return noise_at(p, seed)


def noise_at(p, seed):
    rng = np.random.default_rng(seed)
    perm = np.tile(rng.permutation(256), 3)
    grad = unit(rng.standard_normal((256, 3))).astype(np.float32)
    i = np.floor(p).astype(int)
    f = (p-i).astype(np.float32)
    i &= 255
    w = f*f*f*(f*(f*6-15)+10)
    out = 0
    for c in range(8):
        d = np.array((c & 1, c >> 1 & 1, c >> 2 & 1), np.int32)
        h = perm[perm[perm[i[..., 0]+d[0]]+i[..., 1]+d[1]]+i[..., 2]+d[2]]
        k = np.prod(np.where(d, w, 1-w), axis=-1)
        out = out+k*np.sum(grad[h]*(f-d), axis=-1)
    return out*1.6


def fbm(p, seed=0, octaves=5, gain=.5):
    return sum(gain**o*noise3(np.asarray(p)*2.**o+17.3*o, seed+o) for o in range(octaves))


# ---- pictures ------------------------------------------------------------------------------------

def png(path, a):
    """a: rows from the top, 8 bit, 3 or 4 channels."""
    h, w, n = a.shape
    a = a.astype(np.int16)
    up = np.vstack([np.zeros((1, w, n), np.int16), a[:-1]])
    left = np.concatenate([np.zeros((h, 1, n), np.int16), a[:, :-1]], 1)
    corner = np.concatenate([np.zeros((h, 1, n), np.int16), up[:, :-1]], 1)
    p = left+up-corner
    pa, pb, pc = abs(p-left), abs(p-up), abs(p-corner)
    paeth = np.where((pa <= pb) & (pa <= pc), left, np.where(pb <= pc, up, corner))
    rows = np.concatenate([np.full((h, 1), 4, np.uint8), ((a-paeth) & 255).astype(np.uint8).reshape(h, -1)], 1)

    def chunk(kind, data):
        return struct.pack('>I', len(data))+kind+data+struct.pack('>I', zlib.crc32(kind+data))
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, {3: 2, 4: 6}[n], 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(rows.tobytes(), 9))+chunk(b'IEND', b''))


def jpg(path, a, quality=88):
    """a: rows from the top, 0..1, as displayed."""
    h, w = a.shape[:2]
    img = bpy.data.images.new('jpg', w, h, alpha=False)
    px = np.ones((h, w, 4), 'f')
    px[..., :3] = np.clip(a[::-1], 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw, img.file_format = str(path), 'JPEG'
    img.save(quality=quality)
    bpy.data.images.remove(img)


def bleed(a, turns=40):
    """The colour of the leaves' edge run out under the clear part, so that mipmaps have no dark rim."""
    c, k = a[..., :3].copy(), (a[..., 3] > .5).astype(float)
    c *= k[..., None]
    for _ in range(turns):
        s, n = np.zeros_like(c), np.zeros_like(k)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            s += np.roll(c, (dy, dx), (0, 1))
            n += np.roll(k, (dy, dx), (0, 1))
        new = (k == 0) & (n > 0)
        c[new] = s[new]/n[new][:, None]
        k[new] = 1
    c[k == 0] = a[a[..., 3] > .5][:, :3].mean(0)
    return np.dstack([c, a[..., 3]])


def scene(w, h, samples=64):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.world = bpy.data.worlds.new('sky')
    sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
    sc.render.engine = 'CYCLES'
    cycles_device(sc)
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.seed = samples, False, 1
    sc.cycles.max_bounces, sc.cycles.transparent_max_bounces = 3, 64
    sc.render.film_transparent = True
    sc.view_settings.view_transform = 'Raw'
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = 'OPEN_EXR', 'RGBA'
    sc.render.image_settings.color_depth = '32'
    return sc


def ortho(eye, at, size):
    from mathutils import Vector
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    bpy.context.collection.objects.link(cam)
    cam.location = eye
    cam.rotation_mode = 'QUATERNION'
    d = Vector(at)-Vector(eye)
    cam.rotation_quaternion = d.to_track_quat('-Z', 'Y')
    cam.data.type, cam.data.ortho_scale, cam.data.clip_end = 'ORTHO', size, 500
    bpy.context.scene.camera = cam
    return cam


def shot():
    """The render as rows from the top: linear colour (not premultiplied) and alpha."""
    sc = bpy.context.scene
    tmp = Path(bpy.app.tempdir)/'shot.exr'
    sc.render.filepath = str(tmp)
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(str(tmp), check_existing=False)
    w, h = img.size
    a = np.empty(w*h*4, 'f')
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    a = a.reshape(h, w, 4)[::-1].astype(float)
    a[..., :3] /= np.maximum(a[..., 3:], 1e-4)
    return a


# ---- leaves, one by one ----------------------------------------------------------------------------

class Leaves:
    """Small coloured faces. x and y are the sheet, z is how near they lie to the eye."""
    def __init__(self, seed):
        self.p, self.f, self.c, self.n = [], [], [], 0
        self.rng = np.random.default_rng(seed)
        self.at = np.zeros(3)

    def add(self, p, f, c):
        self.p.append(np.asarray(p, float)+self.at)
        self.f.append(np.asarray(f, int)+self.n)
        self.c.append(np.clip(np.broadcast_to(c, (len(p), 3)), 0, 1))
        self.n += len(p)

    def sheet(self, P, C):
        """A grid of points, (n, m, 3), and their colours."""
        n, m = P.shape[:2]
        i = np.arange((n-1)*m).reshape(n-1, m)[:, :-1].ravel()
        self.add(P.reshape(-1, 3), np.stack([i, i+1, i+m+1, i+m], 1), C.reshape(-1, 3))

    def leaf(self, at, a, long, wide, low, tip, rib=None, curl=.2, roll=0., rise=.0, point=1., vein=0., n=8):
        """at: the stalk's end; a: its heading. point > 1 is a blunt leaf, < 1 a lance."""
        t = np.linspace(0, 1, n)[:, None]
        s = np.array((-1., -.55, -.07, .07, .55, 1.))[None]
        prof = np.sin(np.pi*np.clip(t, .015, .985)**(.72*point))**.8
        x, y = t*long, s*prof*wide/2
        z = rise*t*long-curl*long*t*t+abs(s)*prof*wide*.22
        y, z = y*math.cos(roll)-z*math.sin(roll), y*math.sin(roll)+z*math.cos(roll)
        P = np.dstack([at[0]+x*math.cos(a)-y*math.sin(a), at[1]+x*math.sin(a)+y*math.cos(a), at[2]+z])
        k = self.rng.uniform(.86, 1.12)
        C = lerp(low, tip, np.clip(t[..., None]*.9+.1*abs(s)[..., None], 0, 1))*k
        if vein:
            C = C*(1+vein*np.sin(t*22-abs(s)*3)[..., None]*(abs(s)[..., None] > .1))
        if rib is not None:
            C = np.where(abs(s)[..., None] < .1, rib*k, C)
        self.sheet(P, np.broadcast_to(C, (*P.shape[:2], 3)))

    def strand(self, pts, w0, w1, low, tip=None):
        """A stem or a blade of grass along pts."""
        pts = np.asarray(pts, float)
        t = np.linspace(0, 1, len(pts))[:, None]
        d = unit(np.gradient(pts, axis=0))
        side = np.stack([-d[:, 1], d[:, 0], 0*d[:, 0]], 1)
        w = lerp(w0, w1, t)/2
        P = np.stack([pts-side*w, pts+vec(0, 0, 1)*w*.7, pts+side*w], 1)
        c = lerp(low, low if tip is None else tip, t)
        self.sheet(P, np.stack([c*.88, c*1.06, c*.94], 1))

    def ball(self, at, r, c, flat=1., n=8):
        th, ph = np.meshgrid(np.linspace(0, 2*np.pi, n+1), np.linspace(.02, np.pi-.02, n//2+2), indexing='ij')
        d = np.dstack([np.cos(th)*np.sin(ph), np.sin(th)*np.sin(ph), np.cos(ph)*flat])
        self.sheet(np.asarray(at)+d*np.asarray(r), np.broadcast_to(c, (*d.shape[:2], 3)))

    def mesh(self, place, key):
        """What reaches over the rim of its place is left out; a stalk may touch the rim it grows from."""
        p, f, c = np.concatenate(self.p), np.concatenate(self.f), np.concatenate(self.c)
        lo, hi = np.array(place[:2])+.02, np.array(place[2:])-.02
        if key in ('pine', 'snow', 'frond', 'fern'):
            lo[0] -= .05
        elif key.startswith('moss'):
            hi[1] += .05
        elif key in GROUND and not key.startswith('bush'):
            lo[1] -= .05
        q = p[f][..., :2]
        f = f[((q > lo) & (q < hi)).all((1, 2))]
        m = bpy.data.meshes.new('leaves')
        m.from_pydata(p.tolist(), [], f.tolist())
        m.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.c_[linear(c), np.ones(len(c))].ravel())
        m.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
        o = bpy.data.objects.new('leaves', m)
        bpy.context.collection.objects.link(o)
        return o


def needle_bough(l, dark, mid, new, long=1.88, snow=0):
    """2 x 1: a twig along x with side twigs, needles all round them."""
    r = l.rng
    wood = rgb('5b4330')

    def needles(a, b, n, size, z, tipness):
        a, b = np.asarray(a), np.asarray(b)
        head = math.atan2(*(b-a)[1::-1])
        for i in range(n):
            t = (i+r.random())/n
            p = a+(b-a)*t
            for s in (-1, 1):
                h = head+s*r.uniform(.45, 1.05)
                L = size*r.uniform(.75, 1.2)*(1-.35*t)
                q = p+vec(math.cos(h), math.sin(h))*L
                c = lerp(lerp(dark, mid, r.random()), new, np.clip(tipness*t**2+r.uniform(-.1, .15), 0, 1))
                zz = z+r.uniform(-.02, .03)
                w = .0085
                nx, ny = -math.sin(h)*w, math.cos(h)*w
                l.add([(p[0]-nx, p[1]-ny, zz), (p[0]+nx, p[1]+ny, zz), (q[0]+nx*.5, q[1]+ny*.5, zz+.02), (q[0]-nx*.5, q[1]-ny*.5, zz+.02)],
                      [(0, 1, 2, 3)], np.array([c*.72, c*.72, c*1.08, c*1.08]))
    yy = lambda x: .5+.03*math.sin(x*2.6)
    l.strand([(x, yy(x), .1) for x in np.linspace(.0, long, 12)], .03, .008, wood)
    blobs = []
    n = 19
    for i in range(n):
        x = .05+(long-.18)*(i/(n-1))**.95
        t = x/long
        reach = .46*np.clip((1-t)*2.1, .12, 1)**.8*(.62+.38*min(1, t*4+.35))
        for s in (-1, 1):
            L = reach*r.uniform(.8, 1.08)
            a = s*r.uniform(.72, .98)
            p0 = vec(x+r.uniform(-.02, .02), yy(x))
            p1 = p0+vec(math.cos(a), math.sin(a))*L*1.08
            z = .12+.1*r.random()
            l.strand([(*p0, z), (*p1, z)], .014, .005, wood)
            needles(p0, p1, int(12+L*46), .085, z+.01, .9)
            for k in range(int(L*9)):
                u = .3+.62*r.random()
                q0 = p0+(p1-p0)*u
                b = a+r.choice((-1, 1))*r.uniform(.5, .9)
                q1 = q0+vec(math.cos(b), math.sin(b))*L*.36
                needles(q0, q1, 9, .075, z+.03, 1)
            if r.random() < snow:
                blobs += [(p0+(p1-p0)*u, .055+.05*(1-t)*r.random(), a) for u in np.arange(.18, .98, .1)]
    needles((long-.2, yy(long-.2)), (long, yy(long)), 16, .07, .2, 1)
    if snow:
        for x in np.arange(.04, long-.05, .06):
            blobs.append((vec(x, yy(x)+r.uniform(-.02, .02)), .05+.025*r.random(), 0))
        for p, size, a in blobs:
            j = r.uniform(-.012, .012, 2)
            l.ball((p[0]+j[0], p[1]+j[1], .28+.03*r.random()), (size*1.15, size*.9, size*.7), rgb('e9f0f8')*r.uniform(.93, 1.02), n=14)


def frond(l, dark, mid, new, long=1.92, half=.45, pairs=27, x0=.0, y0=.5, slim=.56):
    """2 x 1: a fern's frond, its leaflets cut into teeth."""
    r = l.rng
    rib = lerp(mid, rgb('c8b468'), .45)
    l.strand([(x0+x, y0, .2) for x in np.linspace(0, long, 10)], .034, .008, rib*.9, rib)
    for i in range(pairs):
        t = (i+.6)/pairs
        x = x0+long*(.06+.93*t)
        L = half*np.clip(np.sin(np.pi*np.clip(t*.86+.13, 0, 1))**.75, .06, 1)
        for s in (-1, 1):
            a = s*lerp(1.32, .75, t)+r.uniform(-.05, .05)
            n = max(4, int(L*30))
            z = .1+.06*(i % 2)+r.uniform(0, .02)
            hue = lerp(lerp(dark, mid, r.random()*.8+.2), new, t*.45)
            d, q = vec(math.cos(a), math.sin(a)), vec(-math.sin(a), math.cos(a))
            l.strand([(x, y0, z+.03), (*(vec(x, y0)+d*L), z+.01)], .009, .004, rib)
            for k in range(n):
                u = (k+.5)/n
                w = long/pairs*slim*(1-u**2.2*.8)
                p = vec(x, y0)+d*L*u
                for e in (-1, 1):
                    l.leaf((*p, z+.01*u), a+e*1.05, w*1.02, L/n*1.45, hue*.8, lerp(hue, new, .5*u), curl=.12, roll=e*.25, n=4)
            l.leaf((*(vec(x, y0)+d*L*.93), z), a, L*.09+.01, .02, hue, new, n=4)


def spray(l, leaf, twig, arms=9, per=7, size=.2, dark=None, mid=None, new=None, spread=.9):
    """1 x 1: some twigs of leaves beside and over each other, so that no star shows in the crown."""
    r = l.rng
    turn = r.uniform(0, 6.28)
    at = [(.5+.245*math.cos(turn+k*1.2566), .5+.245*math.sin(turn+k*1.2566), .3*(k % 2), .225) for k in range(5)]
    for x, y, z, reach in at+[(.5+r.uniform(-.06, .06), .5+r.uniform(-.06, .06), .5, .26)]:
        twigs(l, leaf, twig, (x, y, z), reach, max(5, round(arms*.6)), max(3, round(per*.55)), size, dark, mid, new, spread)


def twigs(l, leaf, twig, centre, reach, arms, per, size, dark, mid, new, spread):
    r = l.rng
    for ring, (far, z) in enumerate(((1., 0.), (.78, .16), (.5, .32))):
        n = max(3, int(arms*(1-.22*ring)))
        for i in range(n):
            a = (i+.5*ring+r.uniform(-.25, .25))/n*2*math.pi
            R = max(.05, reach-size*.45)*far*r.uniform(.78, 1.04)
            bend = r.uniform(-.5, .5)
            pts = [(centre[0]+R*t*math.cos(a+bend*t), centre[1]+R*t*math.sin(a+bend*t), centre[2]+z*.7+.07*t) for t in np.linspace(0, 1, 6)]
            l.strand(pts, .016, .006, twig)
            for k in range(per):
                t = lerp(.05, 1, (k+.6)/per)
                p = np.array([np.interp(t, np.linspace(0, 1, 6), np.array(pts)[:, j]) for j in range(3)])
                h = a+bend*t+(-1)**k*spread*r.uniform(.6, 1.15)*(1-.65*(k == per-1))
                c = lerp(dark, mid, np.clip(.25+.3*ring+r.uniform(-.2, .25), 0, 1))
                leaf(p+vec(0, 0, .02+.02*r.random()), h, size*r.uniform(.8, 1.15), c, lerp(c, new, r.uniform(.2, .75)), ring)


def sprite_broad(l):
    r = l.rng
    spray(l, lambda p, h, s, a, b, k: l.leaf(p, h, s, s*.62, a, b, b*1.12, .3, r.uniform(-.5, .5), r.uniform(-.1, .5), 1.05, .05),
          rgb('6b513a'), arms=9, per=8, size=.17, dark=rgb('2f5520'), mid=rgb('588a2e'), new=rgb('a3bf48'))


def sprite_canopy(l):
    r = l.rng
    spray(l, lambda p, h, s, a, b, k: l.leaf(p, h, s, s*.36, a, b, lerp(b, rgb('d9e08a'), .5), .35, r.uniform(-.6, .6), r.uniform(-.1, .5), .95, .04),
          rgb('4f4430'), arms=9, per=8, size=.2, dark=rgb('173f2a'), mid=rgb('2f6d3b'), new=rgb('7aa845'))


def sprite_mangrove(l):
    r = l.rng
    spray(l, lambda p, h, s, a, b, k: l.leaf(p, h, s, s*.5, a if r.random() > .06 else rgb('b9a63a'), b, b*1.1, .2, r.uniform(-.5, .5), r.uniform(0, .5), 1.2),
          rgb('77543c'), arms=10, per=8, size=.135, dark=rgb('294a2b'), mid=rgb('4c763c'), new=rgb('96b055'))


def sprite_acacia(l):
    r = l.rng

    def comb(p, h, s, a, b, k):                       # a stalk with small leaflets on both sides
        d = vec(math.cos(h), math.sin(h), 0)
        l.strand([p, p+d*s], .007, .004, a)
        for i in range(8):
            for e in (-1, 1):
                l.leaf(p+d*s*(i+.6)/8, h+e*1.1, .052, .023, a, b, curl=.1, roll=r.uniform(-.5, .5), n=4, point=1.2)
    spray(l, comb, rgb('6d4a33'), arms=9, per=6, size=.19, dark=rgb('655625'), mid=rgb('a3862f'), new=rgb('dcb048'))
    for _ in range(3):
        a = r.uniform(0, 6.28)
        p = vec(.5+.27*math.cos(a), .5+.27*math.sin(a), .5)
        for e in (-.35, .3):
            l.leaf(p, a+e, .12, .036, rgb('8e2a1f'), rgb('cf4a33'), curl=.1)


def sprite_moss(l):
    """Hangs from the top edge, x across."""
    r = l.rng
    for i in range(30):
        x, L = r.uniform(.12, .88), r.uniform(.45, .97)
        L *= 1-.55*abs(x-.5)/.5
        y = np.linspace(1., 1-L, 9)
        wig = r.uniform(-.03, .03)
        z = r.uniform(0, .2)
        c = lerp(rgb('56702c'), rgb('a3b352'), r.random())
        l.strand([(x+wig*math.sin(v*7+i), v, z) for v in y], .014, .005, c*.8, c)
        for k in range(int(L*46)):
            v = 1-L*r.random()**.85
            l.leaf((x+wig*math.sin(v*7+i), v, z+.01), -math.pi/2+r.uniform(-1.1, 1.1), .062, .024, c*.85, c*1.12, n=4)


def grass(l, w, h, n, base, body, tip, lean=.55, head=None, width=.02):
    """w x h: a tuft that rises from the middle of the lower edge."""
    r = l.rng
    order = np.sort(r.random(n))
    for i, k in enumerate(order):
        s = r.uniform(-1, 1)
        x0 = w/2+s*w*.27
        L = h*(.97-.42*abs(s))*r.uniform(.55, 1.0)
        bend = s*lean*L*r.uniform(.5, 1.25)+r.uniform(-.06, .06)
        droop = r.uniform(0, .16)*L
        t = np.linspace(0, 1, 9)
        x = np.clip(x0+bend*t**1.7, .015, w-.015)
        y = L*t-droop*t**4
        c = lerp(body, tip, r.uniform(-.2, .35))
        z = i*.004
        l.strand(np.c_[x, y, z+.02*t], width*r.uniform(.8, 1.25), .003, lerp(base, body, .35)*r.uniform(.85, 1.05), lerp(c, tip, .7))
        if head is not None and i % head[1] == 0:
            for q in range(9):
                u = 1-.035*q
                l.leaf((np.interp(u, t, x), np.interp(u, t, y), z+.04), math.pi/2-bend*1.2+(-1)**q*.55, .055, .02, head[0]*.85, head[0]*1.1, n=4)


def reed(l):
    grass(l, 1, 2, 26, rgb('4d5a2a'), rgb('6f8a35'), rgb('b5b45a'), .16, width=.034)
    r = l.rng
    for i in range(6):
        x = .2+.12*i+r.uniform(-.03, .03)
        y = r.uniform(1.35, 1.8)
        l.strand([(lerp(.5, x, .6), 0, .2), (x, y, .24)], .018, .012, rgb('6d7c38'), rgb('8b8a48'))
        l.ball((x, y, .25), (.032, .13, .03), rgb('6a3f24'), n=12)
        l.strand([(x, y+.12, .25), (x, y+.2, .25)], .01, .004, rgb('a08a50'))


def bush(l):
    r = l.rng
    spray(l, lambda p, h, s, a, b, k: l.leaf(p, h, s, s*.55, a, b, b*1.1, .25, r.uniform(-.5, .5), r.uniform(0, .5), 1.1, .04),
          rgb('5a4632'), arms=10, per=9, size=.145, dark=rgb('29482a'), mid=rgb('466f30'), new=rgb('86a344'))


def scrub(l, dense=1):
    """Dry twigs from the middle of the lower edge, small grey-gold leaves."""
    r = l.rng

    def grow(p, a, L, d):
        q = p+vec(math.cos(a), math.sin(a), .03)*L
        if not (.04 < q[0] < .96 and q[1] < .95):
            return
        l.strand([p, (p+q)/2+vec(*r.uniform(-.012, .012, 2), 0), q], .012-.002*d, .009-.002*d, rgb('6b4c38'), rgb('8d6a4c'))
        for _ in range(1+2*d):
            c = lerp(rgb('6f6a3a'), rgb('a08c4c'), r.random())
            l.leaf(p+(q-p)*r.random()+vec(0, 0, .02), a+r.uniform(-1.3, 1.3), .062, .03, c*.85, lerp(c, rgb('c9b273'), .4), n=4, point=1.2)
        if d < 3+(p[0] % .1 > .05):
            for s in (-1, 1):
                grow(q, a+s*r.uniform(.25, .65), L*r.uniform(.7, .9), d+1)
    for i in range(8):
        grow(vec(.5+.02*(i-3.5), .0, 0), math.pi/2+(i-3.5)*.28, .25, 0)


def lupine(l):
    r = l.rng
    grass(l, 1, 1, 14, rgb('3e5e28'), rgb('5f8a35'), rgb('96b04a'), .5)
    for i in range(6):
        x, h = .17+.13*i+r.uniform(-.03, .03), r.uniform(.62, .95)
        l.strand([(lerp(.5, x, .5), 0, .2), (x, h, .25)], .014, .006, rgb('55752f'), rgb('7d8f4a'))
        for k in range(46):
            t = k/46
            y = h-.02-t*.42*h
            a = r.uniform(0, 6.28)
            c = lerp(rgb('b99bf0'), rgb('7a4fd0'), t)*r.uniform(.88, 1.12)
            l.ball((x+(.008+.034*t**.6)*math.cos(a), y, .3+.03*math.sin(a)), (.017, .014, .012), c, n=6)


def daisy(l):
    r = l.rng
    grass(l, 1, 1, 16, rgb('4a5e24'), rgb('738b32'), rgb('b0a94a'), .5)
    for i in range(12):
        x, h = .13+.066*i+r.uniform(-.03, .03), r.uniform(.4, .93)
        l.strand([(lerp(.5, x, .45), 0, .2), (x, h, .25)], .01, .006, rgb('5d7530'))
        petal = rgb(('ffc62e', 'ffd75a', 'ff8f3c')[i % 3])
        for k in range(9):
            l.leaf((x, h, .3), k*.698+i, .058, .03, petal*.86, petal, n=5, point=1.3, curl=.0)
        l.ball((x, h, .32), (.017, .017, .012), rgb('8a4a1c'), n=8)


PALE, PINE = rgb('8fae4a'), (rgb('1f4326'), rgb('34682f'), rgb('86a848'))
FERN = (rgb('27512a'), rgb('457a33'), rgb('8aa845'))
# name: (column, row from the top, columns, rows) of 256 px, and what draws it
TREE = dict(
    pine=(0, 0, 2, 1, lambda l: needle_bough(l, *PINE)),
    snow=(2, 0, 2, 1, lambda l: needle_bough(l, rgb('24453a'), rgb('3b6350'), rgb('7b9a72'), snow=.66)),
    frond=(0, 1, 2, 1, lambda l: frond(l, *FERN)),
    broad=(2, 1, 1, 1, sprite_broad), broad2=(3, 1, 1, 1, sprite_broad),
    canopy=(0, 2, 1, 1, sprite_canopy), canopy2=(1, 2, 1, 1, sprite_canopy),
    mangrove=(2, 2, 1, 1, sprite_mangrove), mangrove2=(3, 2, 1, 1, sprite_mangrove),
    acacia=(0, 3, 1, 1, sprite_acacia), acacia2=(1, 3, 1, 1, sprite_acacia),
    moss=(2, 3, 1, 1, sprite_moss), moss2=(3, 3, 1, 1, sprite_moss))
GROUND = dict(
    green=(0, 0, 2, 1, lambda l: grass(l, 2, 1, 78, rgb('2c451c'), rgb('527a2b'), rgb('9fb04c'), .7)),
    gold=(2, 0, 2, 1, lambda l: grass(l, 2, 1, 74, rgb('6f5522'), rgb('b88a35'), rgb('e6c06c'), .75, (rgb('e8c56a'), 5))),
    red=(0, 1, 2, 1, lambda l: grass(l, 2, 1, 62, rgb('6b3a20'), rgb('b0612f'), rgb('e6a659'), .85, (rgb('d98a55'), 6))),
    fern=(2, 1, 2, 1, lambda l: frond(l, *FERN, pairs=22)),
    reed=(0, 2, 1, 2, reed), bush=(1, 2, 1, 1, bush), bush2=(2, 2, 1, 1, bush), scrub=(3, 2, 1, 1, scrub),
    lupine=(1, 3, 1, 1, lupine), daisy=(2, 3, 1, 1, daisy), scrub2=(3, 3, 1, 1, scrub))
ROOTED = ('green', 'gold', 'red', 'reed', 'scrub', 'scrub2', 'lupine', 'daisy')      # these stand on the lower edge
ATLAS = dict(leaves=TREE, ground=GROUND)


def rect(name, trim=.004):
    """u0, v0, u1, v1 of a picture; v runs up here, write() turns it."""
    if name in FAR:                      # the whole picture: its rim is clear
        c, r, i = FAR[name]
        return c/FC, 1-(r+1)/FR, (c+1)/FC, 1-r/FR-.002
    c, r, w, h = (TREE.get(name) or GROUND[name])[:4]
    return c/4+trim, 1-(r+h)/4+trim*(name not in ROOTED), (c+w)/4-trim, 1-r/4-trim


def atlas(name, big=2):
    sc = scene(1024*big, 1024*big, 48)
    for i, (key, (c, r, w, h, draw)) in enumerate(ATLAS[name].items()):
        l = Leaves(1000+i)
        l.at = vec(c, 4-r-h, 0)
        draw(l)
        l.mesh((c, 4-r-h, c+w, 4-r), key)
    m = bpy.data.materials.new('leaf')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    col, out = nt.nodes.new('ShaderNodeAttribute'), nt.nodes.new('ShaderNodeOutputMaterial')
    col.attribute_name = 'Col'
    lit = nt.nodes.new('ShaderNodeBsdfDiffuse')
    nt.links.new(col.outputs['Color'], lit.inputs[0])
    nt.links.new(lit.outputs[0], out.inputs[0])
    for o in bpy.context.collection.objects:
        o.data.materials.append(m)
    ortho((2, 2, 5), (2, 2, 0), 4)

    def small(a, soft=True):
        k = a[..., 3:]
        s = np.concatenate([a[..., :3]*k, k], 2).reshape(1024, big, 1024, big, 4).mean((1, 3))
        s[..., :3] /= np.maximum(s[..., 3:], 1e-4)
        return s
    a = small(shot())
    a[..., :3] = display(a[..., :3]*1.12)
    # The normal as the eye sees it.
    geo, mul = nt.nodes.new('ShaderNodeNewGeometry'), nt.nodes.new('ShaderNodeVectorMath')
    mul.operation = 'MULTIPLY_ADD'
    mul.inputs[1].default_value, mul.inputs[2].default_value = (.5,)*3, (.5,)*3
    glow = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(geo.outputs['Normal'], mul.inputs[0])
    nt.links.new(mul.outputs[0], glow.inputs[0])
    nt.links.new(glow.outputs[0], out.inputs[0])
    sc.cycles.samples = 8
    n = small(shot())
    k = n[..., 3] > .5
    v = np.where(k[..., None], n[..., :3]*2-1, UP)
    v = unit(v*vec(.95, .95, 1)+vec(0, 0, .1))
    # Leaves cover a little more than they do, or far mipmaps eat them.
    a[..., 3] = np.clip((a[..., 3]-.5)*1.6+.62, 0, 1)
    a = bleed(a)
    png(ART/f'tex/flora_{name}.png', np.round(a*255).astype(np.uint8))
    jpg(ART/f'tex/flora_{name}_n.jpg', bleed(np.dstack([v*.5+.5, k.astype(float)]), 6)[..., :3], 86)
    print('ATLAS', name)


# ---- bark ------------------------------------------------------------------------------------------

def tile_noise(n, seed, scale, power=1.6, stretch=(1, 1)):
    rng = np.random.default_rng(seed)
    f = np.fft.fftfreq(n)*n
    r = np.hypot(f[None]*stretch[0], f[:, None]*stretch[1])
    h = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n)))/(1+(r/scale)**2)**power))
    return np.argsort(np.argsort(h.ravel())).reshape(n, n)/(n*n-1.)


def cells(n, seed, nx, ny, jitter=.8, wob=.0):
    """Tiling cells: distance to the seam between the two nearest, and a number for each cell."""
    rng = np.random.default_rng(seed)
    u, v = np.meshgrid((np.arange(n)+.5)/n, (np.arange(n)+.5)/n)
    u = (u+wob*(tile_noise(n, seed+1, 6)-.5)) % 1
    v = (v+wob*(tile_noise(n, seed+2, 6)-.5)) % 1
    pts = np.stack(np.meshgrid(np.arange(nx), np.arange(ny)), -1).reshape(-1, 2)
    pts = (pts+.5+jitter*(rng.random(pts.shape)-.5)+vec(0, 0)[None])/vec(nx, ny)
    pts[:, 1] += (np.arange(len(pts)) % nx % 2)*.5/ny
    d = np.stack([np.hypot(((u-p[0]+.5) % 1-.5)*nx, ((v-p[1]+.5) % 1-.5)*ny) for p in pts])
    o = np.argsort(d, 0)
    a, b = np.take_along_axis(d, o[:2], 0)
    return b-a, rng.random(len(pts))[o[0]]


def sheet(name, col, height, steep, quality=86):
    gx = (np.roll(height, -1, 1)-np.roll(height, 1, 1))*steep
    gy = (np.roll(height, -1, 0)-np.roll(height, 1, 0))*steep        # rows run down, the map's green runs up
    n = unit(np.dstack([-gx, gy, np.ones_like(gx)]))
    jpg(ART/f'tex/flora_{name}.jpg', col, quality)
    jpg(ART/f'tex/flora_{name}_n.jpg', n*.5+.5, quality)
    print('SHEET', name, 'mean', col.mean((0, 1)).round(3))


def paint(k, *stops):
    """k 0..1 through colours."""
    at = np.linspace(0, 1, len(stops))
    return np.dstack([np.interp(k, at, [s[i] for s in stops]) for i in range(3)])


def bark():
    n = 512
    seam, who = cells(n, 11, 7, 3, .85, .09)
    seam2, _ = cells(n, 15, 15, 9, .9, .05)
    fine, big, run = tile_noise(n, 12, 70, 1.1), tile_noise(n, 13, 5), tile_noise(n, 14, 60, 1.2, (1, .12))
    plate = step(.02, .42, seam)
    h = plate*(.75+.25*who)+.16*step(0, .2, seam2)+.18*fine+.2*run
    k = np.clip(.62*plate*(.8+.35*who)+.2*run+.14*(fine-.3)+.1*(big-.5), 0, 1)
    sheet('bark', paint(k, rgb('2c211b'), rgb('6d5545'), rgb('a68a72'), rgb('cdb59b')), h, 3.2)


def grain():
    """Long fibres: bleached wood, stilt roots, fern trunks."""
    n = 512
    a, b, c = tile_noise(n, 21, 90, 1.2, (1, .07)), tile_noise(n, 22, 24, 1.4, (1, .1)), tile_noise(n, 23, 5)
    split = step(.22, .05, tile_noise(n, 24, 30, 1.3, (1, .06)))
    h = .5*a+.6*b-.9*split
    k = np.clip(.25+.35*a+.35*b+.15*(c-.5)-.55*split, 0, 1)
    sheet('grain', paint(k, rgb('2e2822'), rgb('75695d'), rgb('b1a593'), rgb('ddd2c0')), h, 3.4)


def rib():
    """One rib of the column plant across, 25 cm up: a ridge with a woolly cushion and spines."""
    n = 256
    u, v = np.meshgrid((np.arange(n)+.5)/n, (np.arange(n)+.5)/n)
    v = 1-v
    fine, big = tile_noise(n, 31, 50, 1.1), tile_noise(n, 32, 5)
    ridge = np.sin(np.pi*u)
    col = paint(np.clip(.12+.72*ridge+.12*(big-.5)+.12*(fine-.5), 0, 1), rgb('1d382d'), rgb('3a6446'), rgb('74925c'))
    h = .35*ridge**.5+.03*fine
    for at in (.25, .75):
        r = np.hypot((u-.5)*1.0, (v-at)*1.)
        wool = step(.095, .05, r)
        col = lerp(col, rgb('d9b27a')*(.85+.3*fine[..., None]), wool[..., None])
        h += .2*wool
        for q in range(9):
            a = q*2*math.pi/9+.3
            t = np.clip((u-.5)*math.cos(a)+(v-at)*math.sin(a), 0, .23)
            d = np.hypot(u-.5-t*math.cos(a), v-at-t*math.sin(a))
            s = step(.011, .005, d)*(t > .03)
            col = lerp(col, rgb('f4e6c6'), s[..., None])
            h += .12*s
    sheet('rib', col, h, 2.2, 88)


def ice():
    """One face of a shard: bright worn edges, cracks and frost inside. Two metres high."""
    n = 512
    u, v = np.meshgrid((np.arange(n)+.5)/n, (np.arange(n)+.5)/n)
    seam, who = cells(n, 41, 3, 5, .95, .12)
    seam2, _ = cells(n, 43, 8, 11, .95, .1)
    big, fine, run = tile_noise(n, 44, 4), tile_noise(n, 45, 80, 1.1), tile_noise(n, 46, 40, 1.3, (1, .1))
    edge = step(.10, .0, np.minimum(u, 1-u)+.05*(run-.5))
    crack = step(.05, .0, seam)*(.35+.65*who)+.35*step(.05, .0, seam2)*step(.5, .8, big)
    k = np.clip(.34+.34*(big-.5)+.22*(who-.5)+.2*(run-.5)+.4*edge+.5*crack+.1*(fine-.5), 0, 1)
    h = .5*who*step(0, .1, seam)-.25*crack+.1*run+.05*fine-.5*edge
    sheet('ice', paint(k, rgb('3a8fb2'), rgb('7cc3d9'), rgb('bfe4ef'), rgb('f6fcfe')), h, 2.)


# ---- models -----------------------------------------------------------------------------------------

class Model:
    """Triangles by material, with normals, places in the pictures and colours."""
    def __init__(self, seed):
        self.parts, self.rng = {}, np.random.default_rng(seed)

    def add(self, mat, p, n, uv, c, f):
        q = self.parts.setdefault(mat, dict(p=[], n=[], uv=[], c=[], f=[], count=0))
        p = np.asarray(p, float).reshape(-1, 3)
        q['f'].append(np.asarray(f, int).reshape(-1, 3)+q['count'])
        for k, v in (('p', p), ('n', unit(np.asarray(n, float).reshape(-1, 3))), ('uv', np.asarray(uv, float).reshape(-1, 2)),
                     ('c', np.clip(np.broadcast_to(c, p.shape), 0, 1))):
            q[k].append(v)
        q['count'] += len(p)

    def grid(self, mat, P, UV, C, N=None, close=True):
        """Points (rings, round, 3); outward is to the right of the way up. close: the last column is the first."""
        n, m = P.shape[:2]
        if N is None:
            around = np.roll(P[:, :-1], -1, 1)-np.roll(P[:, :-1], 1, 1) if close else np.gradient(P, axis=1)
            if close:
                around = np.concatenate([around, around[:, :1]], 1)
            N = unit(np.cross(around, np.gradient(P, axis=0)))
        i = (np.arange(n-1)[:, None]*m+np.arange(m-1)[None]).ravel()
        f = np.stack([i, i+1, i+m+1, i, i+m+1, i+m], 1).reshape(-1, 3)
        a, b, c = (P.reshape(-1, 3)[f[:, k]] for k in range(3))
        w = np.cross(b-a, c-a)
        f = np.where((np.sum(w*N.reshape(-1, 3)[f].sum(1), 1) < 0)[:, None], f[:, ::-1], f)[np.linalg.norm(w, axis=1) > 1e-7]
        self.add(mat, P, N, UV, C.reshape(-1, 3) if np.ndim(C) > 1 else C, f)

    def tube(self, mat, pts, radii, sides, turns=1, tall=1., c=1., lobes=None, twist=0., v0=0.):
        """Bark round a line. turns: how often the sheet goes round; tall: metres of one sheet up.
        lobes(angle, height) scales the radius; c(points, i) or a colour."""
        pts = np.asarray(pts, float)
        d = unit(np.gradient(pts, axis=0))
        x = unit(np.cross(d[0], vec(.31, .95, .05) if abs(d[0][2]) > .5 else UP))
        X = []
        for t in d:
            x = unit(x-t*np.dot(x, t))
            X.append(x)
        X = np.array(X)
        Y = np.cross(d, X)
        a = np.linspace(0, 2*np.pi, sides+1)
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        r = np.asarray(radii, float)[:, None]*np.ones((1, sides+1))
        if lobes:
            r = r*lobes(a[None], pts[:, 2:3])
        A = a[None]+twist*run[:, None]
        P = pts[:, None]+r[..., None]*(np.cos(A)[..., None]*X[:, None]+np.sin(A)[..., None]*Y[:, None])
        go = np.linalg.norm(np.diff(P, axis=1), axis=2)
        go = np.concatenate([0*go[:, :1], np.cumsum(go, 1)], 1)
        UV = np.dstack([go/np.maximum(go[:, -1:], 1e-6)*turns, np.broadcast_to(run[:, None]/tall+v0, r.shape)])
        C = np.broadcast_to(c(P) if callable(c) else np.broadcast_to(c, (3,)), P.shape)
        self.grid(mat, P, UV, np.array(C))
        return P

    def card(self, mat, at, n, up, w, h, pic, normal, c, foot=False):
        """A picture at a place. foot: `at` is the middle of its lower edge."""
        n = unit(n)
        x = unit(np.cross(up, n))
        y = np.cross(n, x)
        u0, v0, u1, v1 = rect(pic)
        q = np.array([(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)])+(vec(0, .5) if foot else 0)
        P = at+q[:, :1]*w*x+q[:, 1:]*h*y
        self.add(mat, P, normal(P) if callable(normal) else np.broadcast_to(normal, P.shape),
                 [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], c(P) if callable(c) else c, [(0, 1, 2), (0, 2, 3)])

    def strip(self, mat, pts, wide, drop, pic, c, normal, flip=1.):
        """A bough or frond along pts, folded like a roof: its edges hang `drop` below the ridge."""
        pts = np.asarray(pts, float)
        n = len(pts)
        d = unit(np.gradient(pts, axis=0))
        side = np.cross(d, UP)
        side = np.where(np.linalg.norm(side, axis=1, keepdims=True) < .2, unit(np.cross(d, vec(.3, 1, 0))), unit(side))
        top = unit(np.cross(side, d))
        w = (np.broadcast_to(wide, n)/2)[:, None]
        g = np.broadcast_to(drop, n)[:, None]
        P = np.stack([pts+side*w-top*g, pts, pts-side*w-top*g], 1)
        u0, v0, u1, v1 = rect(pic)
        t = np.linspace(0, 1, n)
        UV = np.stack([np.stack([lerp(u0, u1, t), np.full(n, lerp(v0, v1, k))], 1) for k in ((0, .5, 1) if flip > 0 else (1, .5, 0))], 1)
        slope = np.arctan2(g, np.maximum(w, 1e-6))
        N = np.stack([top*np.cos(slope)+side*np.sin(slope), top, top*np.cos(slope)-side*np.sin(slope)], 1)
        N = unit(N*.55+normal(P)*.75)
        self.grid(mat, P, UV, np.broadcast_to(c(P, t) if callable(c) else c, P.shape), N, close=False)

    def tris(self):
        return sum(len(np.concatenate(q['f'])) for q in self.parts.values())

    def joined(self):
        return {m: {k: np.concatenate(q[k]) for k in ('p', 'n', 'uv', 'c', 'f')} for m, q in self.parts.items()}

    def points(self):
        return np.concatenate([np.concatenate(q['p']) for q in self.parts.values()])

    def fit(self, h):
        """Its top at h."""
        z = max(p[:, 2].max() for q in self.parts.values() for p in q['p'])
        for q in self.parts.values():
            q['p'] = [np.where(p > 0, p*vec(1, 1, h/z), p) for p in q['p']]
        return self


def line(a, b, n=5, bow=(0, 0, 0), wild=0., rng=None):
    """From a to b, bowed out by `bow` in the middle."""
    t = np.linspace(0, 1, n)[:, None]
    p = np.asarray(a)+(np.asarray(b)-a)*t+np.asarray(bow)*4*t*(1-t)
    if wild:
        p[1:-1] += rng.normal(0, wild, (n-2, 3))
    return p


def polar(a, r, z=0.):
    return vec(r*math.cos(a), r*math.sin(a), z)


def tinted(base, moss=None, high=1.5, seed=3, foot=.75):
    """Bark darker at the foot, moss where it grows."""
    base = np.asarray(base, float)

    def c(P):
        z = P[..., 2:]
        k = lerp(foot, 1, step(-.1, 1.2, z))*(1+.06*noise3(P*.7, seed))[..., None]
        out = base*k
        if moss is not None:
            m = step(.0, 1.1, .35*noise3(P*vec(.8, .8, .3), seed+5)[..., None]+1.15*(1-z/high))
            out = lerp(out, np.asarray(moss)*k, m*.8)
        return out
    return c


def clump(m, c, R, n, size, pics, crown, light=1., under=-.35, flat=0., tint=(1, 1, 1), dark=.5, tall=1.):
    """Leaf cards over a ball of leaves: they face outward, and their normals point out of the crown."""
    r = m.rng
    c, R = np.asarray(c, float), np.broadcast_to(R, 3).astype(float)
    centre, spread = np.asarray(crown[0], float), np.asarray(crown[1], float)

    def normal(P):
        return unit(.6*unit((P-c)/R)+.55*unit((P-centre)/spread)+.28*UP)
    i = np.arange(n)+.5
    z = 1-(1-under)*i/n
    a = i*2.399963+r.uniform(0, 6.28)
    d = np.c_[np.sqrt(np.maximum(0, 1-z*z))*np.cos(a), np.sqrt(np.maximum(0, 1-z*z))*np.sin(a), z]
    d = unit(d+r.normal(0, .16, d.shape))
    for k in range(n):
        inner = k % 6 == 5
        far = r.uniform(.4, .6) if inner else r.uniform(.74, 1.)
        p = c+d[k]*R*far
        face = unit(d[k]*(1, 1, 1+flat)+r.normal(0, .3, 3)+UP*(.18+flat))
        out = np.clip(np.linalg.norm((p-centre)/spread), 0, 1.1)
        shade = lerp(dark, 1, step(-.75, .75, d[k][2]*.75+.5*(out-.5)+(-.5 if inner else 0)))*light*r.uniform(.93, 1.07)
        warm = r.uniform(-.05, .05)
        s = size*r.uniform(.8, 1.2)
        m.card('leaf', p, face, unit(r.normal(0, 1, 3)), s, s*tall, pics[k % len(pics)], normal,
               np.asarray(tint)*shade*vec(1+warm, 1, 1-warm))


def conifer(m, q, h, r, base, reach, pic, whorls, per, droop, wide, fold, bark_c, profile, normal_up=.35, ragged=.2, stub=0):
    """A trunk with whorls of boughs. q: 0 full, 1 plain."""
    g = m.rng
    lean = g.normal(0, .12, 2)
    axis = lambda z: vec(lean[0]*math.sin(z/h*2.6), lean[1]*math.sin(z/h*3.4+.4), z)
    zs = np.array((-.35, .0, .35, 1.2, 3, 5.5, 8, 10.5, h-.7)) if q == 0 else np.array((-.35, .3, 3.5, h-1.))
    zs[3:] *= 1 if q else 1
    rr = r*np.interp(zs/h, (-.03, 0, .025, .09, .5, 1), (1.7, 1.55, 1.2, 1., .62, .06))
    flare = lambda a, z: 1+.2*np.cos(a*5+.6)*step(.9, 0, z)
    m.tube('bark', [axis(z) for z in zs], rr, 8 if q == 0 else 4, 2, 1.7, bark_c, flare)

    def normal(P):
        out = P*vec(1, 1, 0)
        return unit(unit(out)*step(0, .4, np.linalg.norm(out, axis=-1, keepdims=True))+UP*normal_up)
    for k in range(stub if q == 0 else 0):
        z, a = g.uniform(1.6, base+.6), g.uniform(0, 6.28)
        p = axis(z)
        m.tube('bark', [p, p+polar(a, g.uniform(.5, 1.0), g.uniform(-.1, .15))], (.05, .012), 3, 1, 1, bark_c)
    levels = whorls if q == 0 else round(whorls*.8)
    for i in range(levels):
        t = (i+.15)/levels
        z = base+(h-.45-base)*t**.88
        L0 = reach*profile(t)
        n = max(3, round((per if q == 0 else per*.78)*(1-.42*t)))
        for j in range(n):
            a = (j+.5*(i % 2)+g.uniform(-.28, .28))/n*2*math.pi
            L = L0*g.uniform(1-ragged, 1+ragged*.7)
            p = axis(z+g.uniform(-.16, .16))
            tilt = lerp(-droop, .45, t**2.2)+g.uniform(-.16, .16)
            s = np.linspace(0, 1, 3 if q == 0 else 2)
            sag = L*.14*(1-t)
            line_ = np.array([p+polar(a, L*x*math.cos(tilt), L*x*math.sin(tilt)+sag*(4*x*(1-x))*.6-.0*x) for x in s])
            w = wide*L*(1.15 if q else 1)*g.uniform(.9, 1.1)+.22
            lit = lerp(.74, 1.04, t)*g.uniform(.9, 1.08)

            def c(P, u):
                return lit*lerp(.52, 1.04, step(0, .75, u))[:, None, None]*np.ones(3)*vec(1, 1, .98)
            m.strip('leaf', line_, w*np.interp(s, (0, .5, 1), (.9, 1, .9)), fold*w, pic, c, normal, g.choice((-1, 1)))
    top = axis(h-1.35)
    for k in range(3 if q == 0 else 2):                                 # the leader
        a = k*math.pi/(3 if q == 0 else 2)
        x = polar(a, 1.)
        u0, v0, u1, v1 = rect(pic)
        P = np.array([top-x*.36, top+x*.36, top+x*.3+UP*1.4, top-x*.3+UP*1.4])
        m.add('leaf', P, normal(P+x*.01), [(u0, v0), (u0, v1), (u1, v1), (u1, v0)], 1.02, [(0, 1, 2), (0, 2, 3)])


def pine(m, q):
    conifer(m, q, 14, .28, 2.7, 3.0, 'pine', 27, 7, .5, .62, .24, tinted(vec(.86, .64, .5), rgb('7d8a45'), 1.6),
            lambda t: (np.interp(t, (0, .08, .25, .6, 1), (.7, .95, 1, .66, .17))), ragged=.26, stub=7)


def spruce(m, q):
    conifer(m, q, 12, .28, .75, 2.15, 'snow', 27, 7, .6, .62, .26, tinted(vec(.66, .58, .55)),
            lambda t: np.interp(t, (0, .08, .5, 1), (.86, 1, .62, .12)), normal_up=.5, ragged=.16)


def broadleaf(m, q):
    g = m.rng
    c = tinted(vec(.83, .78, .7), rgb('74883c'), 1.8)
    flare = lambda a, z: 1+.24*np.cos(a*5+.4)*step(1.0, -.1, z)+.05*np.cos(a*3+z)
    top = vec(.12, -.08, 3.7)
    m.tube('bark', [(0, 0, -.35), (0, 0, 0), (.0, .0, .4), (.02, 0, 1.2), (.05, -.03, 2.5), top], np.array((1.9, 1.65, 1.22, 1, .9, .86))*.4,
           10 if q == 0 else 5, 3, 1.8, c, flare, v0=0)
    balls = [((0, .1, 8.6), 2.05)]
    for i in range(6):
        balls.append((polar(i*1.047+g.uniform(-.2, .2), 2.35*g.uniform(.9, 1.1), 6.1+.75*(i % 2)+g.uniform(-.25, .3)), g.uniform(1.6, 1.95)))
    for i in range(3):
        balls.append((polar(i*2.09+.5, 1.25, 7.9+g.uniform(-.2, .3)), 1.65))
    for k, (p, R) in enumerate(balls):
        p = np.asarray(p)
        if q == 0 or k < 5:
            m.tube('bark', line(top-UP*.25, p-UP*.25, 4 if q == 0 else 2, (*(p[:2]*-.06), .3*(p[2] < 8)), .08, g),
                   np.array((.2, .15, .1, .045)) if q == 0 else (.2, .05), 5 if q == 0 else 3, 1, 1.6, c)
        clump(m, p, vec(R, R, R*.84), 104 if q == 0 else 17, 1.02 if q == 0 else 2.15, ('broad', 'broad2'), ((0, 0, 7), (4.1, 4.1, 3.9)))
    m.fit(11)


def canopy(m, q):
    """The Assembly's giant: buttress roots, a clean column, a wide crown in storeys."""
    g = m.rng
    ways = np.array([k*2*np.pi/7+g.uniform(-.2, .2) for k in range(7)])
    long = g.uniform(.85, 1.15, 7)

    def lobes(a, z):
        f = 1+.05*np.cos(a*9+z*.4)
        for w, l in zip(ways, long):
            d = np.angle(np.exp(1j*(a-w)))
            f = f+2.35*l*np.exp(-(d/.2)**2)*np.clip(1-z/(5.6*l), 0, 1.06)**2.6
        return f
    zs = (-.6, 0, .35, .9, 1.7, 2.8, 4.2, 6, 9, 13, 17) if q == 0 else (-.6, .5, 2.2, 5.5, 17)
    moss = tinted(vec(.8, .72, .62), rgb('6f8c3a'), 9, 8)
    m.tube('bark', [(.35*math.sin(z/7), .25*math.sin(z/9), z) for z in zs], np.interp(zs, (0, 5, 17), (1.02, 1.0, .74)),
           42 if q == 0 else 14, 7, 3.2, moss, lobes)
    top = vec(.23, .24, 16.6)
    crown = ((0, 0, 19), (10.5, 10.5, 7))
    pads = [((0, 0, 24.2), 4.0, 1.7)]
    pads += [(polar(i*2*math.pi/5+.3, 4.9, 22.6+g.uniform(-.4, .4)), g.uniform(3, 3.5), 1.6) for i in range(5)]
    pads += [(polar(i*2*math.pi/8+g.uniform(-.15, .15), 8.0*g.uniform(.92, 1.1), 19.7+g.uniform(-.9, .9)), g.uniform(2.6, 3.2), 1.35) for i in range(8)]
    pads += [(polar(i*2*math.pi/3+1.1, 4.4, 17.6+g.uniform(-.5, .5)), 2.0, .95) for i in range(3)]
    for k, (p, R, H) in enumerate(pads):
        p = np.asarray(p)
        if q == 0 or 0 < k < 7:
            mid = vec(p[0]*.42, p[1]*.42, lerp(top[2], p[2], .62))
            pts = np.array([top-UP*g.uniform(0, 1.4), lerp(top, mid, .55)+UP*.25, mid, lerp(mid, p, .6)-UP*.1, p-UP*.35*H])
            m.tube('bark', pts if q == 0 else pts[[0, 2, 4]], np.array((.46, .36, .27, .17, .07))[slice(None) if q == 0 else [0, 2, 4]],
                   6 if q == 0 else 3, 2, 3, moss)
        n = round((62 if q == 0 else 7.6)*R*R/9)+(8 if q == 0 else 2)
        clump(m, p, vec(R, R, H), n, 1.75 if q == 0 else 3.5, ('canopy', 'canopy2'), crown, under=-.3, flat=.35, dark=.42)
        if q == 0:                                                       # moss and creepers hang from the storeys
            for _ in range(6):
                a = g.uniform(0, 6.28)
                s = p+polar(a, R*g.uniform(.5, .98), -.25*H)
                m.card('leaf', s-UP*1.1, polar(a, 1), UP, 1.3, g.uniform(2.2, 3.6), g.choice(('moss', 'moss2')), unit(polar(a, 1)+UP*.3), g.uniform(.6, .85))
    m.fit(26)


def fern_tree(m, q):
    g = m.rng
    pts = np.array([(0, 0, -.3), (0, 0, 0), (.03, .02, .5), (.12, .05, 1.8), (.16, .1, 3.4), (.1, .1, 5.0)])
    if q:
        pts = pts[[0, 2, 5]]
    rr = np.interp(pts[:, 2], (-.3, 0, .5, 1.8, 5), (.42, .4, .27, .215, .17))
    m.tube('bark', pts, rr, 8 if q == 0 else 4, 2, .8, tinted(vec(.42, .31, .23), rgb('5d6d2c'), 2.4), lambda a, z: 1+.09*np.cos(a*4+z*9))
    top = vec(.1, .1, 5.0)

    def normal(P):
        return unit((P-top)*vec(1, 1, .4)+UP*1.2)

    def arch(a, L, up, fall, wide, tint, n, base=0.):
        s = np.linspace(0, 1, n)
        p = np.array([top+UP*base+polar(a, L*(.96*x-.1*x**3), L*(up*x-fall*x**2.3)) for x in s])
        m.strip('leaf', p, wide, .2*wide, 'frond', lambda P, u: np.asarray(tint)*lerp(.5, 1.03, step(0, .5, u))[:, None, None]*np.ones(3), normal, g.choice((-1, 1)))
    N = 15 if q == 0 else 9
    for k in range(N):
        arch(k*2.399+g.uniform(-.15, .15), g.uniform(2.9, 3.5), g.uniform(.55, .85), g.uniform(.95, 1.25), 1.2, vec(1, 1, 1)*g.uniform(.88, 1.02), 8 if q == 0 else 4)
    for k in range(9 if q == 0 else 5):
        arch(k*2.399+1.1, g.uniform(2.0, 2.5), g.uniform(1.15, 1.35), g.uniform(.75, .95), .95, vec(1.04, 1.05, .95), 7 if q == 0 else 4, .05)
    for k in range(10 if q == 0 else 4):                                    # last year's, brown, round the trunk
        a = k*2.399+.4
        L = g.uniform(1.5, 2.3)
        s = np.linspace(0, 1, 4 if q == 0 else 3)
        p = np.array([top-UP*.1+polar(a, .16+.5*math.sin(x*1.9)*L*.42, -L*x**1.3) for x in s])
        m.strip('leaf', p, .8, .12, 'frond', lambda P, u: np.broadcast_to(vec(.8, .47, .3)*lerp(.6, .95, u)[:, None, None], P.shape), lambda P: unit(P*vec(1, 1, 0)+UP*.2))
    if q == 0:                                                             # young ones, still rolled up
        for k in range(4):
            a = k*1.571+.5
            p = [top+polar(a, .1+.25*x, 1.15*x) for x in np.linspace(0, 1, 5)]
            e = np.array(p[-1])
            p += [e+polar(a, .17*math.sin(w)*(1-w/8), .17*(1-math.cos(w))*(1-w/8)) for w in np.linspace(.7, 5.2, 8)]
            m.tube('bark', p, np.linspace(.045, .02, len(p)), 4, 1, .5, vec(.45, .74, .5))
    m.fit(7)


def mangrove(m, q):
    g = m.rng
    c = tinted(vec(.72, .57, .47), None, foot=.55)
    neck = vec(.1, 0, 2.35)
    m.tube('bark', [neck-UP*.75, neck, (.22, .08, 3.2), (.1, .2, 4.3)] if q == 0 else [neck-UP*.6, (.1, .2, 4.3)], (.2, .36, .3, .24) if q == 0 else (.34, .24),
           8 if q == 0 else 4, 2, 1.4, c)
    n = 13 if q == 0 else 7
    for k in range(n):                                                     # stilt roots, some of them forked
        a = k*2*math.pi/n+g.uniform(-.17, .17)
        R, z = g.uniform(1.0, 2.2), g.uniform(1.5, 2.5)
        s = np.linspace(0, 1, 6 if q == 0 else 3)
        p = np.array([(neck[0]*(1-x), 0, 0)+polar(a, .12+(R-.12)*math.sin(x*1.45)/math.sin(1.45), z+.18*math.sin(x*3)-(z+.35)*x**2.1) for x in s])
        m.tube('bark', p, np.interp(s, (0, .5, 1), (.12, .085, .06)), 5 if q == 0 else 3, 1, 1.2, c)
        if q == 0 and k % 2:
            b = p[2]
            e = polar(a+g.uniform(.35, .6), R*g.uniform(.6, .8), -.3)
            m.tube('bark', line(b, e, 4, (0, 0, .22)), (.06, .055, .05, .04), 4, 1, 1.2, c)
    crown = ((0, 0, 5.2), (3.7, 3.7, 2.6))
    top = vec(.1, .2, 4.2)
    balls = [((.1, 0, 6.6), 1.55)]+[(polar(i*2*math.pi/7+g.uniform(-.2, .2), 2.15*g.uniform(.88, 1.12), 5.25+.6*(i % 2)), g.uniform(1.25, 1.5)) for i in range(7)]
    for k, (p, R) in enumerate(balls):
        p = np.asarray(p)
        if q == 0 or k < 4:
            m.tube('bark', line(top-UP*g.uniform(0, .9), p-UP*.2, 4 if q == 0 else 2, (*(p[:2]*.05), -.15), .06, g), np.array((.15, .11, .07, .03)) if q == 0 else (.14, .04),
                   5 if q == 0 else 3, 1, 1.3, c)
        clump(m, p, vec(R, R, R*.72), 76 if q == 0 else 17, 1.0 if q == 0 else 1.85, ('mangrove', 'mangrove2'), crown, flat=.15, dark=.45)
    m.fit(8)


def acacia(m, q):
    g = m.rng
    c = tinted(vec(.78, .55, .42), None, foot=.7)
    fork = vec(.12, -.05, 1.35)
    m.tube('bark', [(0, 0, -.3), (0, 0, 0), (-.03, .02, .5), fork] if q == 0 else [(0, 0, -.3), fork], (.46, .4, .25, .23) if q == 0 else (.38, .23),
           9 if q == 0 else 5, 2, 1.2, c, lambda a, z: 1+.2*np.cos(a*4+.5)*step(.7, -.1, z)+.08*np.cos(a*2+z*4), twist=.5)
    pads = [((.3, .1, 5.35), 1.55)]
    pads += [(polar(i*2*math.pi/5+.25+g.uniform(-.2, .2), 2.15*g.uniform(.9, 1.1), 4.95+g.uniform(-.25, .3)), g.uniform(1.25, 1.5)) for i in range(5)]
    pads += [(polar(i*2*math.pi/4+.8, 3.05*g.uniform(.92, 1.08), 4.3+g.uniform(-.25, .25)), g.uniform(.95, 1.15)) for i in range(4)]
    for k, (p, R) in enumerate(pads):
        p = np.asarray(p)
        if q == 0 or k in (0, 1, 2, 3, 4, 5):
            a = math.atan2(p[1], p[0])
            mid = fork+polar(a+.5*(-1)**k, .42*np.hypot(p[0], p[1]), .46*(p[2]-fork[2]))
            pts = np.array([fork-UP*.2, lerp(fork, mid, .5)+polar(a+1.2, .14*(-1)**k), mid, lerp(mid, p, .55)+UP*.12, p-UP*.12])
            m.tube('bark', pts if q == 0 else pts[[0, 2, 4]], np.array((.15, .12, .095, .065, .025))[slice(None) if q == 0 else [0, 2, 4]], 5 if q == 0 else 3, 1, 1.1, c)
            if q == 0:
                for s in (-1, 1):
                    m.tube('bark', [pts[3], p+polar(a+s*1.3, R*.6, -.05)], (.05, .015), 3, 1, 1, c)
        clump(m, p, vec(R, R, .42), 92 if q == 0 else 17, .84 if q == 0 else 1.75, ('acacia', 'acacia2'), ((0, 0, 3.6), (4, 4, 2.2)), under=-.25, flat=.9, dark=.52)
    m.fit(6)


def deadwood(m, q):
    g = m.rng
    c = tinted(vec(1., .95, .89), None, foot=.5)
    path = np.array([(0, 0, -.3), (0, 0, 0), (.02, .02, .45), (.1, -.03, 1.3), (-.02, -.1, 2.3), (.16, .02, 3.3), (.1, .14, 4.2), (.28, .2, 5.0)])
    rr = np.array((.46, .4, .28, .25, .21, .155, .1, .012))
    if q:
        path, rr = path[[0, 2, 4, 7]], rr[[0, 2, 4, 7]]
    m.tube('bark', path, rr, 10 if q == 0 else 5, 2, 1.7, c, lambda a, z: 1+.26*np.cos(a*5+.5)*step(.9, -.1, z)+.12*np.cos(a*3+z*1.3), twist=.55)

    def limb(p, a, up, L, r, d):
        n = 5-d if q == 0 else 3
        s = np.linspace(0, 1, n)
        kink = g.uniform(-.5, .5)
        pts = np.array([p+polar(a+kink*x*x, L*x*math.cos(up), L*x*math.sin(up)+.2*L*x*x) for x in s])
        pts[1:-1] += g.normal(0, .045*L, (n-2, 3))
        m.tube('bark', pts, r*np.linspace(1, .12, n), (6, 5, 3)[d] if q == 0 else 3, 1, 1.2, c, twist=.4)
        if d < (2 if q == 0 else 0):
            for k in range(3 if d == 0 else 2):
                i = min(n-2, 1+k)
                limb(pts[i], a+(-1)**k*g.uniform(.5, 1.1), up+g.uniform(-.1, .5), L*g.uniform(.38, .6), r*.5, d+1)
    for z, a, up, L, r in ((1.75, .3, .55, 1.15, .1), (2.35, 2.5, .45, 1.8, .13), (2.9, 4.5, .6, 1.6, .115), (3.35, 1.2, .7, 1.35, .09), (3.8, 3.4, .75, 1.05, .07), (4.2, 5.6, .85, .75, .05)):
        p = vec(np.interp(z, path[:, 2], path[:, 0]), np.interp(z, path[:, 2], path[:, 1]), z)
        limb(p, a, up, L, r, 0)
    for k in range(5 if q == 0 else 3):                                    # bare roots
        a = k*2*math.pi/5+.3
        m.tube('bark', [polar(a, .16, .24), polar(a+.1, .55, .07), polar(a+.25, 1.0, -.12)], (.13, .085, .03), 5 if q == 0 else 3, 1, 1, c)
    m.fit(5)


def column(m, q):
    """Ribbed columns of water-holding flesh in one clump, blossoms on top."""
    g = m.rng

    def one(x, y, h, r, ribs, lean):
        rows = (0, .06, .3, .55, .8, .92, .975, 1) if q == 0 else (0, .1, .6, .94, 1)
        half = np.array((.8, .97, 1, .97, .92, .74, .45, .02)) if q == 0 else np.array((.9, 1, .97, .7, .02))
        t = np.asarray(rows, float)
        sides = ribs*2 if q == 0 else 6
        a = np.linspace(0, 2*np.pi, sides+1)
        deep = np.where(np.arange(sides+1) % 2, .74, 1.) if q == 0 else np.ones(sides+1)
        waist = 1-.06*np.sin(t*9+x*7)
        R = (r*half*waist)[:, None]*deep[None]
        z = np.where(t > .9, h-r*1.15*(1-(t-.9)/.1)**1.6, t/.9*(h-r*1.15)) if q == 0 else t*h
        z[0] = -.3
        off = np.stack([x+lean[0]*t**1.5, y+lean[1]*t**1.5], 1)
        P = np.dstack([off[:, :1]+R*np.cos(a), off[:, 1:]+R*np.sin(a), np.broadcast_to(z[:, None], R.shape)])
        U = np.arange(sides+1)/2.+.5 if q == 0 else np.linspace(0, ribs, sides+1)
        UV = np.dstack([np.broadcast_to(U, R.shape), np.broadcast_to(z[:, None]/.5, R.shape)])
        near = np.hypot(P[..., 0], P[..., 1])
        k = lerp(.55, 1, step(-.1, .9, P[..., 2]))*lerp(.8, 1.04, step(.1, .6, near))*g.uniform(.93, 1.05)
        ripe = step(.0, .8, 1-P[..., 2]/h)[..., None]*.45
        C = k[..., None]*lerp(vec(1, 1, 1), vec(1.05, .74, .55), ripe)
        N = np.dstack([np.cos(a)*np.ones_like(R), np.sin(a)*np.ones_like(R), np.broadcast_to((np.interp(t, (0, .9, 1), (0, .25, 6)))[:, None], R.shape)])
        if q == 0:
            around = np.roll(P[:, :-1], -1, 1)-np.roll(P[:, :-1], 1, 1)
            side = unit(np.cross(np.concatenate([around, around[:, :1]], 1), UP))
            N = unit(unit(N)*1.+.35*side)
        m.grid('flesh', P, UV, C, N)
        tip = vec(off[-1, 0], off[-1, 1], h)
        if q == 0:
            for f in range(5):                                             # blossoms: closed cups round the crown
                b = f*1.257+g.uniform(-.3, .3)
                p = tip+polar(b, r*.5, -r*.32)
                e = p+polar(b, .07, .15)
                col = (rgb('ff6a4a'), rgb('ffb347'), rgb('ff7d8d'))[(f+int(h*10)) % 3]
                P2 = np.array([[p+polar(w, .02) for w in np.linspace(0, 2*np.pi, 5)], [e+polar(w, .075) for w in np.linspace(0, 2*np.pi, 5)], [e+UP*.035]*5])
                m.grid('flesh', P2, np.full((3, 5, 2), (.5, .25)), np.stack([np.tile(x, (5, 1)) for x in (col*.8+.1, col+.35, rgb('ffe9a0'))]))
    one(0, 0, 4.5, .35, 8, (.08, .05))
    n = 7
    for i in range(n):
        a = i*2*math.pi/n+g.uniform(-.2, .2)
        h = g.uniform(1.1, 3.4) if i % 2 else g.uniform(2.3, 3.7)
        r = g.uniform(.2, .27)
        if q == 0 or h > 1.6:
            one(.52*math.cos(a), .52*math.sin(a), h, r, 7, polar(a, .1*h)[:2])


# ---- rocks: a radius for every direction, or for every angle and height -------------------------------

def octa(n):
    """The unit directions of an n x n picture of the whole ball: its middle is up, its corners are down.
    What would be the equator is drawn down to 30 degrees below it, so that the folds lie in the ground."""
    t = np.linspace(-1, 1, n)
    x, y = np.meshgrid(t, -t)
    z = 1-abs(x)-abs(y)
    sx, sy = np.where(x >= 0, 1, -1), np.where(y >= 0, 1, -1)
    d = unit(np.dstack([np.where(z < 0, (1-abs(y))*sx, x), np.where(z < 0, (1-abs(x))*sy, y), z]))
    down = np.degrees(np.arccos(np.clip(d[..., 2], -1, 1)))
    down = np.radians(np.interp(down, (0, 60, 90, 120, 180), (0, 78, 120, 146, 180)))
    flat = unit(d[..., :2]+1e-9)
    return np.dstack([flat*np.sin(down)[..., None], np.cos(down)])


def faceted(d, seed, planes, low, high, soft):
    rng = np.random.default_rng(seed)
    i = np.arange(planes)+.5
    z, a = 1-2*i/planes, i*2.399963
    n = unit(np.c_[np.sqrt(1-z*z)*np.cos(a), np.sqrt(1-z*z)*np.sin(a), z]+rng.normal(0, .22, (planes, 3)))
    h = rng.uniform(low, high, planes)
    e = 0
    for k in range(planes):
        e = e+np.exp(-np.minimum(h[k]/np.maximum(d@n[k], 1e-3), 9)/soft)
    return -soft*np.log(e)


def joints(p, seed, n, wide, bent, often, tall=1.):
    """Cracks: n planes through the rock, a little bent, each open here and closed there."""
    rng = np.random.default_rng(seed)
    out = 0.
    for k in range(n):
        a = unit(rng.standard_normal(3)*(1, 1, tall))
        far = abs(p@a-rng.uniform(-.5, .5)/often+bent*noise3(p*1.7*often, seed+k)+bent*.25*noise3(p*7*often, seed+k+20))
        out = np.maximum(out, step(wide, 0, far)*step(-.05, .3, noise3(p*1.2*often+k*5.1, seed+k+40)))
    return out


def boulder(d):
    d2 = unit(d+.05*np.dstack([noise3(d*2.3+k*9., 58) for k in range(3)]))
    r = np.minimum(faceted(d2, 5, 13, .49, .55, .005), faceted(d2, 6, 60, .575, .64, .003))
    p = d*r[..., None]
    big, fine = fbm(p*2.2, 60, 3), fbm(p*9, 61, 5, .6)
    crack = joints(p, 65, 4, .013, .06, 1.6)
    grit = noise3(p*55, 71)+.6*noise3(p*110, 72)
    r = r+.016*big+.006*fine-.016*crack+.0011*grit
    lichen = step(.28, .45, fbm(p*5, 70, 4, .6))*step(-.3, .4, d[..., 2])
    k = np.clip(.52+.15*fine+.2*big-.5*crack+.09*grit, 0, 1)
    c = paint(k, rgb('2f2f30'), rgb('5c5955'), rgb('7f7972'), rgb('a39b8e'))
    return r, lerp(c, rgb('97945f')*(.8+.35*k[..., None]), .42*lichen[..., None])


def beds(h, seed):
    """Beds of rock of uneven thickness along h: how far out each stands, and how strongly it is marked."""
    h = h+.38*np.sin(h*1.7+seed)
    i = np.floor(h).astype(int)
    f = h-i
    k = np.random.default_rng(seed).random(256)
    return np.interp(f, (0, .07, .6, .88, 1), (.25, 1, .92, .55, .0)), .25+.75*k[i & 255]


def redrock(d):
    d2 = unit(d+.06*np.dstack([noise3(d*2.1+k*9., 78) for k in range(3)]))
    r = np.minimum(faceted(d2, 23, 12, .49, .55, .006), faceted(d2, 24, 50, .58, .64, .004))
    p = d*r[..., None]
    big, fine = fbm(p*2, 80, 3), fbm(p*10, 81, 5, .6)
    h = p[..., 2]+.05*noise3(p*1.6, 82)+.16*p[..., 0]
    band, hard = beds(h*6.5, 84)                              # soft beds are worn back
    hue = noise3(np.dstack([0*h, 0*h, h*7+3.3]), 83)
    grit = noise3(p*50, 86)+.6*noise3(p*105, 87)
    r = r+.016*big+.006*fine-.02*(1-band)*hard+.0011*grit
    k = np.clip(.5+.11*fine+.12*big+.2*(band-.6)+.34*hue+.07*grit, 0, 1)
    c = paint(k, rgb('4e261d'), rgb('7b4230'), rgb('9d5d42'), rgb('c08e68'))
    return r, c*(1-.25*(1-step(.0, .5, band))*hard)[..., None]


def mossrock(d):
    d2 = unit(d+.05*np.dstack([noise3(d*2.2+k*9., 88) for k in range(3)]))
    r = np.minimum(faceted(d2, 41, 12, .49, .54, .008), faceted(d2, 42, 50, .575, .63, .005))
    p = d*r[..., None]
    big, fine = fbm(p*2.2, 90, 3), fbm(p*9, 91, 5, .6)
    crack = joints(p, 92, 5, .014, .06, 1.6)
    grow = step(.2, .5, d[..., 2]+.55*big+.12*fine+.22*crack)
    fluff = fbm(p*26, 94, 3, .7)
    r = r+.018*big+.008*fine*(1-grow)-.03*crack*(1-.7*grow)+grow*(.022+.009*fluff+.012*fbm(p*8, 95, 2))
    k = np.clip(.45+.16*fine+.22*big-.5*crack+.09*noise3(p*55, 97), 0, 1)
    c = paint(k, rgb('2a2928'), rgb('55524c'), rgb('78736a'), rgb('9a9487'))
    g = paint(np.clip(.45+.42*fluff+.35*fbm(p*5, 96, 3), 0, 1), rgb('242e14'), rgb('434f20'), rgb('667034'), rgb('929250'))
    return r, lerp(c, g, grow[..., None])


ROCKS = dict(boulder=boulder, redrock=redrock, mossrock=mossrock)
SOLID = .25                              # the ball a rock fills: radius .5, its middle this high


def cave(P, N, n, size=1.):
    """How deep each point lies below its surroundings, as a shade."""
    f = np.fft.fftfreq(n)
    out = 1.
    for w, k in ((4, 5.), (14, 2.4)):
        g = np.exp(-2*(np.pi*w)**2*(f[None]**2+f[:, None]**2))
        far = np.dstack([np.real(np.fft.ifft2(np.fft.fft2(P[..., i])*g)) for i in range(3)])
        out = out*np.clip(1-.5*k*np.sum((far-P)*N, -1)/(size*.011*w/4), .55, 1.1)
    return out


def finish_rock(m, name, P, C, sizes, face, close, quality=88, shine=None):
    """P, C: the fine surface over the square. The lods are every so-manieth point of it; what they
    lose goes into the normal map. sizes: (rows, columns) for each lod."""
    n = P.shape[0]
    du, dv = np.gradient(P, axis=1), -np.gradient(P, axis=0)                  # v runs up, rows run down
    N = unit(np.cross(du, dv))
    if np.sum(N*(P-P.mean((0, 1)))) < 0:
        raise SystemExit(f'{name}: inside out')
    pick = [np.round(np.linspace(0, n-1, s)).astype(int) for s in sizes[0]]
    low = P[np.ix_(*pick)]
    nl = smooth_normals(low, close)
    at = [np.interp(np.arange(n), q, np.arange(len(q))) for q in pick]

    def wide(a):
        i, j = (np.minimum(np.floor(x).astype(int), a.shape[k]-2) for k, x in enumerate(at))
        fi, fj = (at[0]-i)[:, None, None], (at[1]-j)[None, :, None]
        return (a[np.ix_(i, j)]*(1-fi)*(1-fj)+a[np.ix_(i+1, j)]*fi*(1-fj)+a[np.ix_(i, j+1)]*(1-fi)*fj+a[np.ix_(i+1, j+1)]*fi*fj)
    N0, T = unit(wide(nl)), wide(np.gradient(low, axis=1))
    T = unit(T-N0*np.sum(T*N0, -1, keepdims=True))
    B = np.cross(N0, T)
    B *= np.sign(np.sum(B*wide(-np.gradient(low, axis=0)), -1, keepdims=True))
    nm = np.dstack([np.sum(N*T, -1), np.sum(N*B, -1), np.maximum(np.sum(N*N0, -1), .15)])
    small = lambda a: a.reshape(n//2, 2, n//2, 2, 3).mean((1, 3))
    shade = cave(P, N, n, np.ptp(P[..., 2])/1.1)[..., None]
    jpg(ART/f'tex/flora_{name}.jpg', small(C*shade), quality)
    jpg(ART/f'tex/flora_{name}_n.jpg', small(unit(nm))*.5+.5, quality)
    lods = []
    for rows, cols in sizes:
        i, j = np.round(np.linspace(0, n-1, rows)).astype(int), np.round(np.linspace(0, n-1, cols)).astype(int)
        q = P[np.ix_(i, j)]
        uv = np.dstack(np.meshgrid(j/(n-1), 1-i/(n-1)))
        lods.append((q, smooth_normals(q, close), uv))
    return lods


def smooth_normals(P, close):
    """close 'ball': the picture folds shut along its rim. 'round': its left edge is its right edge."""
    if close == 'round':
        a = np.concatenate([P[:, -2:-1], P, P[:, 1:2]], 1)
        n = np.cross((a[:, 2:]-a[:, :-2]), -np.gradient(P, axis=0))
        return unit(n)
    n = np.cross(np.gradient(P, axis=1), -np.gradient(P, axis=0))
    for e in (n[0], n[-1], n[:, 0], n[:, -1]):
        e[:] = unit(e)+unit(e[::-1])
    return unit(n)


def ball_rock(name):
    d = octa(2048)
    r, c = ROCKS[name](d)
    r = np.where(r > .61, .61+.065*np.tanh((r-.61)/.065), np.maximum(r, .488))
    P = d*r[..., None]+vec(0, 0, SOLID)
    return P, c


def fin_shape(n=2048):
    """A wall of red sandstone that the wind has worn: a ragged crest, beds, flutes, an undercut foot."""
    u, t = np.meshgrid(np.linspace(0, 1, n), np.linspace(1, 0, n))
    a = u*2*np.pi
    ca, sa = np.cos(a), np.sin(a)
    p = 2.6
    s = (abs(ca)**p+abs(sa)**p)**(-1/p)
    x0 = ca*s
    crest = np.interp(x0, (-1, -.78, -.6, -.42, -.05, .2, .38, .62, .8, 1), (3.9, 5.3, 5.6, 6.8, 7.05, 6.9, 5.7, 5.9, 4.4, 3.4))
    body = np.clip(t/.88, 0, 1)
    z = -.6+(crest+.6)*np.where(t < .88, body**.97, 1)
    lid = np.where(t > .88, np.sqrt(np.clip(1-((t-.88)/.12)**2, 0, 1)), 1)
    width = np.interp(z, (-.6, .3, 1.3, 3, 5, 7), (1.8, 1.68, 1.42, 1.52, 1.42, 1.25))
    thick = np.interp(z, (-.6, .3, 1.2, 3, 5, 7), (1.35, 1.15, .84, .92, .74, .5))
    P = np.dstack([ca*s*width*lid, sa*s*thick*lid, z+.22*(1-lid)])
    q = P*vec(1, 1, .5)
    big = fbm(q*.8, 100, 3)
    h = P[..., 2]+.18*noise3(P*.6, 101)+.1*P[..., 0]
    band, hard = beds(h*1.25, 107)
    fine_bed, some = beds(h*5.1, 108)
    band, thin = 1-(1-band)*hard, 1-(1-fine_bed)*some*.8
    flute = fbm(np.dstack([P[..., 0]*2.2, P[..., 1]*2.2, P[..., 2]*.35]), 103, 4, .55)
    fine = fbm(P*5, 104, 5, .6)
    crack = joints(P-vec(0, 0, 3), 105, 7, .05, .2, .36, .12)
    out = unit(np.dstack([ca*s/width, sa*s/thick, .25*(1-lid)]))
    slab = faceted(unit(np.dstack([ca, sa, (P[..., 2]-3)*.45])), 111, 26, .5, .62, .01)-.58
    grit = noise3(P*13, 112)+.6*noise3(P*27, 113)
    push = .14*big+.17*(band-.7)+.03*thin+.07*flute+.012*fine-.07*crack+1.5*np.clip(slab, -.12, .12)+.005*grit
    P = P+out*(push*(.35+.65*lid))[..., None]
    hue = noise3(np.dstack([0*h, 0*h, h*1.4+1.7]), 106)
    k = np.clip(.5+.09*fine+.1*big+.05*flute+.14*(band-.6)+.36*hue+.06*thin-.2*crack+.07*grit, 0, 1)
    C = paint(k, rgb('4f281e'), rgb('7d4432'), rgb('a06044'), rgb('c2916c'))*(.86+.14*band)[..., None]
    C = lerp(C, rgb('b5603a')*(.8+.3*k[..., None]), step(.9, -.1, P[..., 2])[..., None]*.55)       # dust at the foot
    P[:, -1] = P[:, 0]
    P[..., 2] *= np.where(P[..., 2] > 0, 7/P[..., 2].max(), 1)
    return P, C


def shard(m, q):
    """Spires of blue ice out of a drift of snow. Each face is its own plane."""
    g = m.rng

    def spire(x, y, h, r, tilt, a0, sides):
        d = unit(vec(x*tilt+.02, y*tilt, 1))
        X = unit(np.cross(vec(0, 1, 0), d))
        Y = np.cross(d, X)
        a = np.sort(np.arange(sides)+g.uniform(-.28, .28, sides))/sides*2*np.pi+a0
        R = r*g.uniform(.82, 1.12, sides)
        cut = h*g.uniform(.66, .84, sides)
        c, s = np.cos(a)[:, None], np.sin(a)[:, None]
        o = vec(x, y, 0)
        foot = o+(c*X+s*Y)*(R*1.12)[:, None]-d*.35
        neck = o+(c*X+s*Y)*(R*.8)[:, None]+d*cut[:, None]
        tip = o+d*h+(X*g.uniform(-.3, .3)+Y*g.uniform(-.3, .3))*r
        for i in range(sides):
            j = (i+1) % sides
            for quad in ((foot[i], foot[j], neck[j], neck[i]), (neck[i], neck[j], tip)):
                P = np.array(quad)
                n = unit(np.cross(P[1]-P[0], P[-1]-P[0]))
                z = P[:, 2]
                uv = np.c_[(0, 1, 1, 0) if len(P) == 4 else (0, 1, .5), z/2+.37*i]
                t = step(-.1, h*.95, z)[:, None]
                col = lerp(vec(.5, .78, .92), vec(1, 1, 1), t)*g.uniform(.9, 1.06)
                m.add('ice', P, np.broadcast_to(n, P.shape), uv, col, [(0, 1, 2), (0, 2, 3)][:len(P)-2])
    spire(0, 0, 4, .5, 0, .2, 7 if q == 0 else 5 if q == 1 else 4)
    small = [(.42, .14, 2.7, .3), (-.38, .26, 3.0, .32), (-.12, -.44, 2.3, .3), (.36, -.38, 1.7, .24), (-.5, -.22, 1.5, .22), (.14, .56, 1.6, .24), (.66, -.06, 1.0, .17), (-.62, .5, .9, .16)]
    for k, (x, y, h, r) in enumerate(small[:8 if q == 0 else 6 if q == 1 else 3]):
        spire(x, y, h, r, g.uniform(.45, .75), k*1.1, 6 if q == 0 else 5 if q == 1 else 3)
    rings, sides = ((0, .35, .62, .82, 1), 14) if q == 0 else ((0, .6, 1), 8) if q == 1 else ((0, 1), 5)
    a = np.linspace(0, 2*np.pi, sides+1)
    R = 1.12+.16*np.cos(a*3+1)+.08*np.cos(a*5)
    t = np.array(rings)[::-1, None]
    P = np.dstack([R*t*np.cos(a), R*t*np.sin(a), .42*(1-t**1.7)*(1+.25*np.cos(a*2+.5))-.12*(t > .95)])
    m.grid('ice', P, np.full((*P.shape[:2], 2), (.03, .25))+P[..., :2]*.004, np.broadcast_to(vec(.95, .98, 1.), P.shape))


# ---- ground cover ---------------------------------------------------------------------------------------

def tuft(m, pic, n, w, h, spread, lean, bend=.25, seg=2, c=1.):
    """Bent pictures of grass round a middle; lit from above like the ground they stand on."""
    g = m.rng
    u0, v0, u1, v1 = rect(pic)
    for k in range(n):
        a = k*2.399963+g.uniform(-.3, .3)
        rr = spread*math.sqrt((k+.3)/n)
        out = polar(a, 1)
        side = polar(a+math.pi/2+g.uniform(-.5, .5), 1)
        W, H = w*g.uniform(.85, 1.12), h*g.uniform(.8, 1.08)*(1-.25*rr/max(spread, .01))
        s = np.linspace(0, 1, seg+1)
        mid = np.array([out*rr+out*H*(lean*x+bend*x*x)+UP*(H*(x-.2*bend*x*x)-.03) for x in s])
        P = np.stack([mid-side*W/2, mid+side*W/2], 1)
        flip = g.random() < .5
        U = (u1, u0) if flip else (u0, u1)
        UV = np.array([[(U[0], lerp(v0, v1, x)), (U[1], lerp(v0, v1, x))] for x in s])
        N = np.broadcast_to(unit(UP+out*.35), P.shape)
        C = np.broadcast_to((np.asarray(c)*g.uniform(.9, 1.06)*lerp(.62, 1.04, s)[:, None])[:, None]*np.ones(3), P.shape)
        m.grid('ground', P, UV, C, N, close=False)


def veg_fern(m, q):
    g = m.rng
    for k in range(9):
        a = k*2.399+g.uniform(-.2, .2)
        L = g.uniform(.62, .85)*(1 if k < 6 else .75)
        rise = 1.0 if k < 6 else 1.6
        s = np.linspace(0, 1, 5)
        p = np.array([polar(a, .03+L*(x-.12*x**3), L*(rise*1.25*x-rise*.95*x**2.4)) for x in s])
        m.strip('ground', p, .36, .05, 'fern', lambda P, u: np.broadcast_to(lerp(.55, 1.03, step(0, .5, u))[:, None, None], P.shape),
                lambda P: unit(P*vec(1, 1, 0)*.6+UP), g.choice((-1, 1)))


def veg_bush(m, q):
    g = m.rng
    for k in range(34):
        i = k+.5
        z = 1-1.02*i/34
        a = i*2.399963
        d = unit(vec(math.sqrt(max(0, 1-z*z))*math.cos(a), math.sqrt(max(0, 1-z*z))*math.sin(a), z)+g.normal(0, .12, 3))
        p = vec(0, 0, .22)+d*vec(.36, .36, .4)*g.uniform(.75, 1.05)
        s = g.uniform(.4, .52)
        m.card('ground', p, d+g.normal(0, .3, 3)+UP*.2, unit(g.normal(0, 1, 3)), s, s, ('bush', 'bush2')[k % 2],
               lambda P: unit((P-vec(0, 0, .1))+UP*.35), lerp(.5, 1.03, step(-.1, .8, d[2]))*g.uniform(.92, 1.06))


def veg_flower(m, q):
    tuft(m, 'lupine', 7, .62, .62, .26, .12, .15)
    tuft(m, 'daisy', 7, .6, .46, .4, .3, .2)


VEG = {
    'veg.grass.green': ('Tuft of green grass', lambda m, q: tuft(m, 'green', 15, .95, .5, .33, .2, .3)),
    'veg.grass.gold': ('Tuft of golden steppe grass, in seed', lambda m, q: tuft(m, 'gold', 15, .98, .6, .33, .18, .32)),
    'veg.grass.red': ('Tuft of dry red-land grass', lambda m, q: tuft(m, 'red', 13, .9, .46, .3, .25, .35)),
    'veg.reed': ('Reeds with brown heads', lambda m, q: tuft(m, 'reed', 12, .62, 1.7, .3, .07, .1)),
    'veg.fern': ('Low fern', veg_fern),
    'veg.bush': ('Leafy bush', veg_bush),
    'veg.scrub': ('Dry scrub with small leaves', lambda m, q: (tuft(m, 'scrub', 7, .78, .62, .2, .28, .1), tuft(m, 'scrub2', 7, .7, .52, .3, .5, .1))),
    'veg.flower': ('Meadow flowers, violet spikes and yellow heads', veg_flower)}
# id: what it says, how it grows, radius of the trunk, height, seed, bark (sheet, tint, roughness)
TREES = {
    'flora.pine': ('Tall dark pine, bare below, its boughs in ragged storeys', pine, .28, 14, 3, 'bark'),
    'flora.spruce.snow': ('Narrow spruce under snow, green to the ground', spruce, .28, 12, 5, 'bark'),
    'flora.broadleaf': ('Round-crowned broadleaf on a flared trunk', broadleaf, .4, 11, 7, 'bark'),
    'flora.canopy': ('Giant of the rainforest: buttress roots, a clean column, a wide crown in storeys hung with moss', canopy, 1.1, 26, 11, 'bark'),
    'flora.palmfern': ('Tree fern with arching fronds and rolled young ones', fern_tree, .22, 7, 13, 'grain'),
    'flora.mangrove': ('Mangrove on stilt roots', mangrove, .5, 8, 17, 'grain'),
    'flora.acacia': ('Flat-topped golden thorn tree with red pods', acacia, .25, 6, 19, 'bark'),
    'flora.deadwood': ('Bleached dead tree', deadwood, .25, 5, 23, 'grain'),
    'flora.column': ('Clump of ribbed column succulents in blossom', column, .35, 4.5, 29, 'rib')}
STONES = {
    'flora.boulder': ('Grey boulder with lichen; fills a ball of radius 0.5 whose middle is 0.25 m up', 'boulder'),
    'flora.redrock': ('Bedded red sandstone rock; fills a ball of radius 0.5 whose middle is 0.25 m up', 'redrock'),
    'flora.mossrock': ('Mossy forest rock; fills a ball of radius 0.5 whose middle is 0.25 m up', 'mossrock')}
FC, FR = 8, 3                            # the impostor atlas: 8 x 3 pictures of 256 x 341
FAR = {f'{i}/{s}': ((2*k+s) % FC, (2*k+s)//FC, i) for k, i in enumerate(TREES) for s in (0, 1)}

SHEETS = dict(                           # material: colour, normal, roughness, cut out, tint
    bark=('flora_bark.jpg', 'flora_bark_n.jpg', .93, False), grain=('flora_grain.jpg', 'flora_grain_n.jpg', .9, False),
    rib=('flora_rib.jpg', 'flora_rib_n.jpg', .68, False), leaf=('flora_leaves.png', 'flora_leaves_n.jpg', .78, True),
    ground=('flora_ground.png', 'flora_ground_n.jpg', .85, True), far=('flora_far.png', None, .88, True),
    ice=('flora_ice.jpg', 'flora_ice_n.jpg', .16, False),
    **{k: (f'flora_{k}.jpg', f'flora_{k}_n.jpg', .9, False) for k in ('boulder', 'redrock', 'mossrock', 'fin')})


def tree(i, q):
    text, grow, r, h, seed, sheet_ = TREES[i]
    m = Model(seed)
    grow(m, q)
    for old in ('bark', 'flesh'):
        if old in m.parts:
            m.parts['*'+old] = m.parts.pop(old)
    return Model.named(m, {'*bark': sheet_, '*flesh': sheet_})


def _named(m, names):
    m.parts = {names.get(k, k): v for k, v in m.parts.items()}
    return m


Model.named = staticmethod(_named)


def extent(i):
    """Half the width and the height of a tree's picture."""
    p = tree(i, 0).points()
    return max(abs(p[:, :2]).max()*1.01, .3), p[:, 2].max()


def impostor(i):
    """Two pictures crossed, each a face for both sides, lit like a round crown."""
    m = Model(0)
    w, h = extent(i)
    for s in (0, 1):
        u0, v0, u1, v1 = rect(f'{i}/{s}', 0)
        x = vec(1, 0, 0) if s == 0 else vec(0, 1, 0)
        n = vec(0, -1, 0) if s == 0 else vec(1, 0, 0)
        P = np.array([-x*w, x*w, x*w+UP*h, -x*w+UP*h])
        for e in (1, -1):
            N = unit(np.array([(-x, x, x*.75, -x*.75)[k]*.8+n*e*.75+UP*(.1, .1, .75, .75)[k] for k in range(4)]))
            f = [(0, 1, 2), (0, 2, 3)] if e > 0 else [(0, 2, 1), (0, 3, 2)]
            m.add('far', P, N, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], 1., f)
    return m


def material(name, glow=False):
    """The same finish in Blender: for the impostors and the pictures."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    col, nor, rough, cut = SHEETS[name]
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    img = nt.nodes.new('ShaderNodeTexImage')
    img.image = bpy.data.images.load(str(ART/'tex'/col), check_existing=True)
    img.image.alpha_mode = 'CHANNEL_PACKED'
    att, gam, mul = nt.nodes.new('ShaderNodeAttribute'), nt.nodes.new('ShaderNodeGamma'), nt.nodes.new('ShaderNodeMix')
    att.attribute_name, gam.inputs[1].default_value = 'Col', 2.2
    mul.data_type, mul.blend_type, mul.inputs['Factor'].default_value = 'RGBA', 'MULTIPLY', 1
    nt.links.new(att.outputs['Color'], gam.inputs[0])
    nt.links.new(img.outputs['Color'], mul.inputs[6])
    nt.links.new(gam.outputs[0], mul.inputs[7])
    if glow:
        s = nt.nodes.new('ShaderNodeEmission')
        nt.links.new(mul.outputs[2], s.inputs[0])
    else:
        s = nt.nodes.new('ShaderNodeBsdfPrincipled')
        s.inputs['Roughness'].default_value = rough
        nt.links.new(mul.outputs[2], s.inputs['Base Color'])
        if nor:
            t, nm = nt.nodes.new('ShaderNodeTexImage'), nt.nodes.new('ShaderNodeNormalMap')
            t.image = bpy.data.images.load(str(ART/'tex'/nor), check_existing=True)
            t.image.colorspace_settings.name = 'Non-Color'
            nm.inputs['Strength'].default_value = .6 if cut else 1
            nt.links.new(t.outputs[0], nm.inputs['Color'])
            nt.links.new(nm.outputs[0], s.inputs['Normal'])
    if cut:
        lt, clear, mix = nt.nodes.new('ShaderNodeMath'), nt.nodes.new('ShaderNodeBsdfTransparent'), nt.nodes.new('ShaderNodeMixShader')
        lt.operation, lt.inputs[1].default_value = 'GREATER_THAN', .5
        nt.links.new(img.outputs['Alpha'], lt.inputs[0])
        nt.links.new(lt.outputs[0], mix.inputs[0])
        nt.links.new(clear.outputs[0], mix.inputs[1])
        nt.links.new(s.outputs[0], mix.inputs[2])
        s = mix
    nt.links.new(s.outputs[0], out.inputs[0])
    return m


def into_blender(parts, at=(0, 0, 0), glow=False):
    """parts: material -> p, n, uv (v up), c, f."""
    made = []
    for name, q in parts.items():
        me = bpy.data.meshes.new(name)
        me.from_pydata(q['p'].tolist(), [], q['f'].tolist())
        i = q['f'].ravel()
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', q['uv'][i].ravel())
        me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.c_[q['c'], np.ones(len(q['c']))].ravel())
        me.polygons.foreach_set('use_smooth', np.ones(len(q['f']), bool))
        me.normals_split_custom_set_from_vertices(q['n'].tolist())
        key = name+('.glow' if glow else '')
        mat = bpy.data.materials.get(key)
        if not mat:
            mat = material(name, glow)
            mat.name = key
        me.materials.append(mat)
        o = bpy.data.objects.new(name, me)
        o.location = at
        bpy.context.collection.objects.link(o)
        made.append(o)
    return made


def far():
    """Every tree as it is, unlit, from the front (looking along +Y) and from the side."""
    W, H, big = 256, 341, 3
    page = np.zeros((1024, 2048, 4))
    scene(W*big, H*big, 16)
    for i in TREES:
        w, h = extent(i)
        objs = into_blender(tree(i, 0).joined(), glow=True)
        size = (2*w, h)
        for s in (0, 1):
            eye = (0, -200, h/2) if s == 0 else (200, 0, h/2)
            cam = ortho(eye, (0, 0, h/2), 1)
            sc = bpy.context.scene
            # Stretched to fill its place: the cards undo it.
            sc.render.pixel_aspect_x, sc.render.pixel_aspect_y = 1, 1
            sc.render.resolution_x, sc.render.resolution_y = (W*big, max(8, round(W*big*h/size[0]))) if size[0]/h > W/H else (max(8, round(H*big*size[0]/h)), H*big)
            cam.data.ortho_scale = max(size)
            a = shot()
            k = a[..., 3:]
            a = np.concatenate([a[..., :3]*k, k], 2)
            ys, xs = ((np.arange(n)+.5)/n for n in a.shape[:2])
            fine = np.empty((H, W, 4))
            ry, rx = np.linspace(0, a.shape[0], H*4+1)[:-1].astype(int), np.linspace(0, a.shape[1], W*4+1)[:-1].astype(int)
            fine = a[np.ix_(ry, rx)].reshape(H, 4, W, 4, 4).mean((1, 3))
            fine[..., :3] /= np.maximum(fine[..., 3:], 1e-4)
            fine[..., :3] = display(fine[..., :3]*.72)                        # a crown shades itself, a card does not
            fine[..., 3] = np.clip((fine[..., 3]-.5)*1.4+.66, 0, 1)
            fine[0], fine[:, 0], fine[:, -1] = (fine[0]*(1, 1, 1, 0), fine[:, 0]*(1, 1, 1, 0), fine[:, -1]*(1, 1, 1, 0))
            fine = bleed(fine, 24)
            c, r, _ = FAR[f'{i}/{s}']
            page[r*H:(r+1)*H, c*W:(c+1)*W] = fine
        for o in objs:
            bpy.data.objects.remove(o)
        print('FAR', i, round(w, 2), round(h, 2))
    page[1023] = page[1022]
    png(ART/'tex/flora_far.png', np.round(page*255).astype(np.uint8))


# ---- files -----------------------------------------------------------------------------------------------

def write(path, lods):
    """lods: Models. One node each, named lod0, lod1, lod2; the pictures stay in art/tex."""
    blob, views, acc, meshes, nodes, mats, images, texs, order = b'', [], [], [], [], [], [], [], {}

    def put(a, target, kind, comp, **more):
        nonlocal blob
        blob += b'\0'*(-len(blob) % 4)
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=a.nbytes, target=target))
        blob += a.tobytes()
        acc.append(dict(bufferView=len(views)-1, componentType=comp, count=len(a) if kind != 'SCALAR' else a.size, type=kind, **more))
        return len(acc)-1

    def picture(file):
        if file not in images:
            images.append(file)
            texs.append(dict(sampler=int(file.endswith('png')), source=len(images)-1))
        return dict(index=images.index(file))
    counts = []
    for k, m in enumerate(lods):
        prims = []
        for name, q in m.joined().items():
            if name not in order:
                col, nor, rough, cut = SHEETS[name]
                mat = dict(name=name, pbrMetallicRoughness=dict(baseColorTexture=picture(col), metallicFactor=0, roughnessFactor=rough))
                if nor:
                    mat['normalTexture'] = picture(nor)
                if cut:
                    mat.update(alphaMode='MASK', alphaCutoff=.5, doubleSided=name != 'far')
                order[name] = len(mats)
                mats.append(mat)
            turn = lambda a: np.c_[a[:, 0], a[:, 2], -a[:, 1]].astype('<f4')
            p = turn(q['p'])
            at = dict(POSITION=put(p, 34962, 'VEC3', 5126, min=p.min(0).tolist(), max=p.max(0).tolist()),
                      NORMAL=put(turn(q['n']), 34962, 'VEC3', 5126),
                      TEXCOORD_0=put(np.c_[q['uv'][:, 0], 1-q['uv'][:, 1]].astype('<f4'), 34962, 'VEC2', 5126),
                      COLOR_0=put(np.round(np.c_[q['c'], np.ones(len(q['c']))]*255).astype('u1'), 34962, 'VEC4', 5121, normalized=True))
            f = q['f'].astype('<u2' if len(p) < 65535 else '<u4')
            prims.append(dict(attributes=at, indices=put(f, 34963, 'SCALAR', 5123 if f.itemsize == 2 else 5125), material=order[name]))
        meshes.append(dict(name=f'lod{k}', primitives=prims))
        nodes.append(dict(name=f'lod{k}', mesh=k))
        counts.append(m.tris())
    blob += b'\0'*(-len(blob) % 4)
    doc = dict(asset=dict(version='2.0', generator='frontier_flora.py'), scene=0, scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes,
               materials=mats, textures=texs, images=[dict(uri='../tex/'+f, mimeType='image/'+('png' if f.endswith('png') else 'jpeg')) for f in images],
               samplers=[dict(magFilter=9729, minFilter=9987, wrapS=k, wrapT=k) for k in (10497, 33071)], accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(blob))])
    j = json.dumps(doc, separators=(',', ':')).encode()
    j += b' '*(-len(j) % 4)
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(struct.pack('<III', 0x46546c67, 2, 28+len(j)+len(blob))+struct.pack('<II', len(j), 0x4e4f534a)+j+struct.pack('<II', len(blob), 0x4e4942)+blob)
    return counts, sorted('tex/'+f for f in images)


def rock_lods(name, P, C, sizes, close):
    out = []
    for p, n, uv in finish_rock(None, name, P, C, sizes, None, close):
        m = Model(0)
        r, c = p.shape[:2]
        i = (np.arange(r-1)[:, None]*c+np.arange(c-1)[None])
        a, b, d, e = i, i+1, i+c, i+c+1                          # a b over d e, seen from outside
        if close == 'ball':                                       # the diagonals follow the octahedron's edges
            y, x = np.mgrid[:r-1, :c-1]
            down = (x < (c-1)/2) == (y < (r-1)/2)
        else:
            down = np.zeros((r-1, c-1), bool)
        f = np.concatenate([np.stack([a, d, b], -1)[down], np.stack([b, d, e], -1)[down], np.stack([a, d, e], -1)[~down], np.stack([a, e, b], -1)[~down]])
        q = p.reshape(-1, 3)
        area = np.linalg.norm(np.cross(q[f[:, 1]]-q[f[:, 0]], q[f[:, 2]]-q[f[:, 0]]), axis=1)
        m.add(name, p, n, uv, 1., f[area > 1e-6])
        out.append(m)
    return out


def make(want):
    rows = []

    def save(i, lods, text, **more):
        file = f"nature/{i.replace('.', '_')}.glb"
        counts, tex = write(ART/file, lods)
        rows.append(dict(id=i, file=file, tris=sum(counts), lods=counts, license='CC0', source='tools/bpy/frontier_flora.py',
                         description=text, author='Space Adventure', pbr=True, textures=tex, **more))
        p = lods[0].points()
        print('MODEL', i, counts, 'low', p.min(0).round(2), 'high', p.max(0).round(2), (ART/file).stat().st_size//1024, 'KB')
    ok = lambda i: not want or i in want
    for i in filter(ok, TREES):
        save(i, [tree(i, 0), tree(i, 1), impostor(i)], TREES[i][0])
    for i in filter(ok, STONES):
        text, name = STONES[i]
        save(i, rock_lods(name, *ball_rock(name), ((25, 25), (13, 13), (7, 7)), 'ball'), text)
    if ok('flora.fin'):
        save('flora.fin', rock_lods('fin', *fin_shape(), ((31, 41), (13, 17), (6, 9)), 'round'), 'Fin of bedded red sandstone, worn by the wind, its long side to the front')
    if ok('flora.shard'):
        lods = []
        for q in range(3):
            m = Model(31)
            shard(m, q)
            lods.append(m)
        save('flora.shard', lods, 'Spires of blue ice out of a drift of snow')
    for i in filter(ok, VEG):
        m = Model(sum(map(ord, i)))
        VEG[i][1](m, 0)
        save(i, [m], VEG[i][0])
    manifest = ART/'manifest.json'
    doc = json.loads(manifest.read_text(encoding='utf8'))
    new = {r['id']: r for r in rows}
    old = [new.pop(r['id'], r) for r in doc['assets']]
    doc['assets'] = old+[r for r in rows if r['id'] in new]
    manifest.write_text(json.dumps(doc, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


# ---- pictures to judge them by -------------------------------------------------------------------------------

def read(path):
    """The lods of one of our files: [material -> p, n, uv, c, f], in Blender's frame."""
    raw = Path(path).read_bytes()
    n = struct.unpack_from('<I', raw, 12)[0]
    doc, blob = json.loads(raw[20:20+n]), raw[28+n:]

    def get(i):
        a, wide = doc['accessors'][i], dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4)
        k = dict([(5121, 'u1'), (5123, '<u2'), (5125, '<u4'), (5126, '<f4')])[a['componentType']]
        m = wide[a['type']]
        return np.frombuffer(blob, k, a['count']*m, doc['bufferViews'][a['bufferView']]['byteOffset']).reshape(-1, m)
    out = []
    back = lambda v: np.c_[v[:, 0], -v[:, 2], v[:, 1]].astype(float)
    for mesh in doc['meshes']:
        lod = {}
        for q in mesh['primitives']:
            at, uv = q['attributes'], get(q['attributes']['TEXCOORD_0']).astype(float)
            lod[doc['materials'][q['material']]['name']] = dict(p=back(get(at['POSITION'])), n=back(get(at['NORMAL'])), uv=np.c_[uv[:, 0], 1-uv[:, 1]],
                                                                c=get(at['COLOR_0'])[:, :3]/255., f=get(q['indices']).reshape(-1, 3).astype(int))
        out.append(lod)
    return out


def look(o):
    """Stand them side by side in day light beside a figure of 1.8 m."""
    import frontier_look as fl
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fl.daylight(o.sun, 215, .2)
    bpy.context.scene.cycles.transparent_max_bounces = 64
    bpy.context.scene.cycles.samples = 40
    bpy.context.scene.view_settings.exposure = o.ev
    x, lo, hi = 0., np.full(3, 1e9), np.full(3, -1e9)
    for i in o.ids:
        i, _, scale = i.partition('*')
        scale = float(scale or 1)
        lods = read(ART/f"nature/{i.replace('.', '_')}.glb")
        for k in ([int(v) for v in o.lod.split(',')]):
            if k >= len(lods):
                continue
            q = lods[k]
            pts = np.concatenate([v['p'] for v in q.values()])*scale
            l, h = pts.min(0), pts.max(0)
            at = vec(x-l[0], 0, 0)
            x += h[0]-l[0]+o.gap*max(1.2, .12*(h[0]-l[0]))
            for ob in into_blender(q, at):
                ob.scale = (scale,)*3
            lo, hi = np.minimum(lo, l+at), np.maximum(hi, h+at)
    bpy.ops.mesh.primitive_plane_add(size=4000)
    bpy.context.object.data.materials.append(fl.plain('ground', tuple(float(v) for v in o.ground.split(','))))
    for r, d, at, rgb_ in ((.2, 1.3, .8, (.75, .22, .05)), (.13, .3, 1.62, (.85, .8, .7))):       # the figure
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, location=(lo[0]-.7, -.2, at if d < 1 else .75))
        bpy.context.object.data.materials.append(fl.plain('figure', rgb_))
    lo[2], lo[0] = 0, lo[0]-1
    mid, r = (lo+hi)/2, hi-lo
    if o.eye:
        fl.camera([float(v) for v in o.eye.split(',')], [float(v) for v in o.at.split(',')], o.fov)
    else:
        az, el = math.radians(180+o.az), math.radians(o.el)
        half = math.radians(o.fov)/2
        far_ = max(r[0]/2/math.tan(half), r[2]/2/(math.tan(half)*o.high/o.size))*1.08+r[1]/2
        fl.camera(Vector(mid)+Vector((math.sin(az)*math.cos(el), math.cos(az)*math.cos(el), math.sin(el)))*far_, Vector(mid), o.fov)
    fl.shoot(o.out, o.size, o.high)


def look_args(args):
    import argparse
    a = argparse.ArgumentParser()
    a.add_argument('out')
    a.add_argument('ids', nargs='+', help='ID or ID*scale')
    for k, v in dict(az=20., el=6., sun=38., fov=35., gap=1., ev=-1.1).items():
        a.add_argument('--'+k, type=float, default=v)
    a.add_argument('--size', type=int, default=1400)
    a.add_argument('--high', type=int, default=900)
    a.add_argument('--lod', default='0')
    a.add_argument('--ground', default='.12,.105,.07')
    a.add_argument('--eye')
    a.add_argument('--at')
    look(a.parse_args(args))


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if args[:1] == ['look']:
        look_args(args[1:])
        sys.exit()
    ids = [a for a in args if '.' in a]
    todo = [a for a in args if '.' not in a] or ['tex', 'far', 'make']
    if 'tex' in todo:
        for s in (bark, grain, rib, ice):
            s()
        for s in ATLAS:
            atlas(s)
    if 'far' in todo:
        far()
    if 'make' in todo:
        make(ids)
