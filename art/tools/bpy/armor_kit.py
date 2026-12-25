"""The kit tools/bpy/armor.py builds with: smooth fields over a body, plates
with a worked edge laid on them, straps, bevelled fittings, and the armor's
own surface textures.

A FIELD turns two numbers and a height into a point outside the body:
`Tube` goes round an axis (torso, arm, finger, shin), `Dome` round a point
(skull, shoulder). A field measures the undecimated body once, takes the
greatest radius near each spot and smooths it, so what is laid on it is a
moulded sheet that clears the skin on every body, not a copy of the muscles.

A PART is one mesh on one bone. Everything on it -- the plate, its raised
panel, bolts, buckles -- is joined, because the client fits a part to a body
build as one piece (ArmorSkin.cs).

A plate is a sheet with a rolled edge, open underneath: nobody sees its back,
and a closed one would cost twice the triangles.
"""
import math

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# ---- materials -----------------------------------------------------------------
# name: (display colour, roughness, metallic, texture size, painter)
MATERIALS = {
    "plate":  ((0.80, 0.79, 0.74), 0.48, 0.0, 512, "enamel"),   # off-white enamel, chipped to its primer
    "trim":   ((0.155, 0.165, 0.18), 0.62, 0.25, 256, "steel"),  # graphite
    "metal":  ((0.46, 0.47, 0.49), 0.38, 0.8, 256, "steel"),    # bolts, buckles
    "accent": ((0.90, 0.37, 0.07), 0.5, 0.0, 256, "enamel"),    # the one orange part
    "strap":  ((0.215, 0.21, 0.20), 0.9, 0.0, 256, "web"),      # webbing: V runs across the strap
    "cloth":  ((0.30, 0.30, 0.28), 0.95, 0.0, 256, "cloth"),    # pouches, bedroll
    "glove":  ((0.10, 0.105, 0.11), 0.85, 0.0, 256, "cloth"),
    "boot":   ((0.13, 0.13, 0.135), 0.8, 0.0, 256, "cloth"),    # rubberised upper
    "leather": ((0.27, 0.18, 0.115), 0.85, 0.0, 256, "cloth"),
    "heavy":  ((0.205, 0.245, 0.30), 0.42, 0.55, 512, "blued"),   # Bulwark: blued steel
    "rust":   ((0.40, 0.215, 0.125), 0.82, 0.3, 512, "rust"),     # Raider: scavenged
    "iron":   ((0.47, 0.475, 0.49), 0.48, 0.35, 512, "forged"),
    "bone":   ((0.78, 0.72, 0.58), 0.6, 0.0, 256, "bone"),
    "visor":  ((0.03, 0.085, 0.11), 0.07, 0.55, 0, None),
    "lamp":   ((0.35, 0.95, 1.0), 0.4, 0.0, 0, None),
}
BAND = 0.02         # metres of the texture's foot that hold the worn edge (V = distance to the edge)
PX = 1600.0         # texels a metre


def _noise(rng, n, cells):
    g = rng.random((cells, cells))
    x = np.arange(n) * cells / n
    i, f = x.astype(int) % cells, x % 1
    j, f = (i + 1) % cells, f * f * (3 - 2 * f)
    r = g[i] * (1 - f)[:, None] + g[j] * f[:, None]
    return r[:, i] * (1 - f) + r[:, j] * f


def _fbm(rng, n, base, octaves=4):
    h = sum(_noise(rng, n, min(n, base * 2 ** o)) * 0.5 ** o for o in range(octaves))
    return (h - h.min()) / (h.max() - h.min())


def _step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def paint(kind, col, n, rng):
    """(rgb, height) of one tiling sheet, row 0 at V = 0. Its lowest BAND is the edge of a plate."""
    col = np.array(col)
    low, mid, fine = _fbm(rng, n, 4), _fbm(rng, n, 16), _fbm(rng, n, 48, 3)
    y = np.arange(n)[:, None] / PX                      # metres up from the edge
    near = 1 - _step(y, 0.0, BAND)                       # 1 on the edge
    rgb = np.ones((n, n, 3)) * col
    h = 0.5 * np.ones((n, n))
    if kind == "web":
        v = np.arange(n)[:, None] / n
        u = np.arange(n)[None, :] / n
        rib = np.sin(2 * np.pi * v * 14) * 0.5 + 0.5
        twill = np.sin(2 * np.pi * (u * 40 + v * 14)) * 0.5 + 0.5
        stitch = ((np.abs(v - 0.12) < 0.012) | (np.abs(v - 0.88) < 0.012)) & (u * 26 % 1 < 0.6)
        h = 0.4 + 0.25 * rib + 0.15 * twill + 0.3 * stitch
        rgb = rgb * (0.80 + 0.2 * rib + 0.12 * twill + 0.25 * (low - 0.5))[..., None]
        rgb[stitch] = col * 1.9
        return np.clip(rgb, 0, 1), h * 0.5
    if kind == "cloth":
        u = np.arange(n) / n
        w = np.sin(2 * np.pi * u * 64)
        weave = w[None, :] * w[:, None]
        h = 0.5 + 0.10 * weave + 0.25 * mid
        rgb = rgb * (1 + 0.05 * weave + 0.22 * (mid - 0.5) + 0.25 * near * _step(fine, 0.4, 0.7))[..., None]
        return np.clip(rgb, 0, 1), h * 0.5
    if kind == "enamel":
        # Chips: the paint is gone at the very edge where the noise says so, and rarely further in.
        rim = np.clip(1 - y / 0.005, 0, 1)                  # 1 on the edge, 0 from 5 mm in
        chip = _step(rim * 0.36 + low * 0.34 + mid * 0.34 + fine * 0.14, 0.80, 0.83)
        chip = np.maximum(chip, _step(mid * 0.7 + fine * 0.3, 0.855, 0.87) * 0.9)
        dirt = 0.13 * near * low + 0.10 * _step(low, 0.45, 0.9)
        rgb = rgb * (1 + 0.05 * (low - 0.5) + 0.03 * (fine - 0.5))[..., None]
        rgb = rgb * (1 - dirt[..., None] * np.array([0.75, 0.95, 1.15]))
        primer = np.array([0.27, 0.26, 0.25]) * (0.8 + 0.5 * fine)[..., None]
        rgb = rgb * (1 - chip[..., None]) + primer * chip[..., None]
        h = 0.6 - 0.35 * chip + 0.03 * fine
    elif kind == "steel":
        # Bare where it is rubbed: a bright line on the edge that breaks up inward.
        rub = _step(near * 0.75 + mid * 0.35, 0.80, 0.98)
        rgb = rgb * (1 + 0.30 * (low - 0.5) + 0.18 * (fine - 0.5))[..., None]
        bright = np.array([0.56, 0.57, 0.58]) * (0.8 + 0.4 * fine)[..., None]
        rgb = rgb * (1 - 0.75 * rub[..., None]) + 0.75 * bright * rub[..., None]
        h = 0.5 + 0.10 * fine + 0.06 * mid
    elif kind == "blued":
        rub = _step(near * 0.80 + mid * 0.40, 0.78, 0.98)
        rgb = rgb * (1 + 0.35 * (low - 0.5) + 0.12 * (fine - 0.5))[..., None]
        rgb = rgb + (mid * low)[..., None] * np.array([0.02, 0.03, 0.07])
        bright = np.array([0.62, 0.62, 0.61]) * (0.75 + 0.4 * fine)[..., None]
        scr = _scratch(rng, n, 26)
        k = np.maximum(rub, scr * 0.45)[..., None]
        rgb = rgb * (1 - 0.8 * k) + 0.8 * bright * k
        h = 0.5 + 0.08 * fine - 0.1 * scr
    elif kind == "rust":
        bare = _step(low * 0.6 + mid * 0.4, 0.50, 0.62)
        pit = _step(fine * 0.6 + mid * 0.4, 0.62, 0.74)
        dark = np.array([0.20, 0.13, 0.10])
        lite = np.array([0.62, 0.34, 0.16])
        rgb = rgb * (0.75 + 0.5 * fine)[..., None]
        rgb = rgb * (1 - 0.6 * bare[..., None]) + 0.6 * dark * bare[..., None]
        streak = _step(mid, 0.62, 0.8) * (1 - bare)
        rgb = rgb * (1 - 0.5 * streak[..., None]) + 0.5 * lite * streak[..., None]
        rgb = rgb * (1 - 0.45 * pit[..., None])
        rub = _step(near * 0.75 + mid * 0.4, 0.82, 0.98)[..., None]
        rgb = rgb * (1 - 0.6 * rub) + 0.6 * np.array([0.50, 0.44, 0.40]) * rub
        h = 0.5 + 0.15 * fine - 0.30 * pit + 0.12 * bare
    elif kind == "forged":
        # Hammer marks: shallow dishes that overlap.
        yy, xx = np.mgrid[0:n, 0:n]
        dish = np.ones((n, n))
        for _ in range(520):
            cx, cy, r = rng.random() * n, rng.random() * n, 11 + rng.random() * 11
            d = np.hypot((xx - cx + n / 2) % n - n / 2, (yy - cy + n / 2) % n - n / 2) / r
            dish = np.minimum(dish, np.clip(0.35 + 0.65 * d * d, 0, 1))
        rgb = rgb * (0.84 + 0.18 * dish + 0.22 * (low - 0.5) + 0.10 * (fine - 0.5))[..., None]
        rgb = rgb * (1 - 0.35 * _step(mid * 0.6 + fine * 0.4, 0.66, 0.8)[..., None] * np.array([0.6, 0.9, 1.1]))
        rub = _step(near * 0.75 + mid * 0.4, 0.80, 0.98)[..., None]
        rgb = rgb * (1 - 0.7 * rub) + 0.7 * np.array([0.68, 0.68, 0.67]) * rub
        h = 0.55 * dish + 0.06 * fine
    elif kind == "bone":
        u = np.arange(n)[None, :] / n
        grain = _noise(rng, n, 96)[:1, :].T * np.ones((1, n))
        rgb = rgb * (0.86 + 0.18 * grain + 0.12 * (low - 0.5))[..., None]
        crack = _step(np.abs(mid - 0.5), 0.02, 0.0)
        rgb = rgb * (1 - 0.35 * crack[..., None] * np.array([0.7, 0.9, 1.1]))
        h = 0.5 + 0.12 * grain - 0.2 * crack
    else:
        raise ValueError(kind)
    return np.clip(rgb, 0, 1), h


def _scratch(rng, n, count):
    s = np.zeros((n, n))
    for _ in range(count):
        x, y, a, m = rng.random() * n, rng.random() * n, rng.random() * np.pi, 12 + rng.random() * 40
        t = np.arange(0, m, 0.5)
        s[(y + t * np.sin(a)).astype(int) % n, (x + t * np.cos(a)).astype(int) % n] = 1
    return s


STRENGTH = {"enamel": 3.0, "steel": 1.5, "blued": 1.6, "rust": 5.0, "forged": 1.0, "web": 3.0, "cloth": 2.0, "bone": 2.0,
            "glove": 0.5}       # by kind, or by name: at 40 cm from the eye a full weave breaks into black stripes where the light grazes it


def _image(name, rgb, non_color):
    n = rgb.shape[0]
    img = bpy.data.images.new(name, n, n, alpha=False)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    img.pixels.foreach_set(np.concatenate([rgb, np.ones((n, n, 1))], -1).astype(np.float32).ravel())
    img.pack()
    return img


SHEETS = {}     # painted once a run: every body and piece uses the same sheets


def material(name):
    m = bpy.data.materials.get("armor_" + name)
    if m:
        return m
    col, rough, metal, n, kind = MATERIALS[name]
    m = bpy.data.materials.new("armor_" + name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    lin = tuple(c ** 2.2 for c in col)
    b.inputs["Base Color"].default_value = (*lin, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if name == "lamp":
        b.inputs["Emission Color"].default_value = (*lin, 1)
        b.inputs["Emission Strength"].default_value = 1.0
    if n:
        if name not in SHEETS:
            rgb, h = paint(kind, col, n, np.random.default_rng(sum(map(ord, name))))
            k = STRENGTH.get(name, STRENGTH[kind]) * n / 256
            nrm = np.stack([-(np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k, -(np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k, np.ones_like(h)], -1)
            if kind != "web":                               # no wall where the sheet's top meets its foot
                nrm[0, :, 1] = nrm[-1, :, 1] = 0
            SHEETS[name] = rgb, nrm / np.linalg.norm(nrm, axis=-1, keepdims=True) * 0.5 + 0.5
        rgb, nrm = SHEETS[name]
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = _image("armor_" + name, rgb, False)
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = _image("armor_" + name + "_n", nrm, True)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


# ---- fields --------------------------------------------------------------------
def _dilate(R, wa, wb):
    """Greatest value within an ellipse of wa x wb cells (rows wrap, columns do not)."""
    out = R.copy()
    for i in range(-wa, wa + 1):
        for j in range(-wb, wb + 1):
            if (i / (wa + .5)) ** 2 + (j / (wb + .5)) ** 2 > 1:
                continue
            S = np.roll(R, i, 0)
            if j:
                S = np.concatenate([np.repeat(S[:, :1], j, 1), S[:, :-j]], 1) if j > 0 else np.concatenate([S[:, -j:], np.repeat(S[:, -1:], -j, 1)], 1)
            out = np.maximum(out, S)
    return out


def _blur(R, sa, sb):
    for axis, s in ((0, sa), (1, sb)):
        if s <= 0:
            continue
        m = max(1, int(3 * s))
        w = np.exp(-0.5 * (np.arange(-m, m + 1) / s) ** 2)
        w /= w.sum()
        P = np.concatenate([R[-m:], R, R[:m]], 0) if axis == 0 else np.concatenate([np.repeat(R[:, :1], m, 1), R, np.repeat(R[:, -1:], m, 1)], 1)
        R = np.apply_along_axis(lambda v: np.convolve(v, w, "valid"), axis, P)
    return R


class Field:
    def at(self, a, b, h=0.0):
        """Point at (a, b), h metres out along the surface's normal."""
        p = self.base(a, b)
        return p + self.normal(a, b) * h if h else p

    def normal(self, a, b):
        da, db = self.step
        u, v = self.base(a + da, b) - self.base(a - da, b), self.base(a, b + db) - self.base(a, b - db)
        n = u.cross(v)
        if n.length < 1e-12:
            return self.out(a, b)
        n.normalize()
        return n if n.dot(self.out(a, b)) > 0 else -n

    def scale(self, a, b):
        """Metres per unit of a and of b there."""
        da, db = self.step
        return ((self.base(a + da, b) - self.base(a - da, b)).length / (2 * da),
                (self.base(a, b + db) - self.base(a, b - db)).length / (2 * db))

    def frame(self, a, b, h=0.0, turn=0.0):
        """(origin, x along +a, y along +b, z out) on the surface, turned `turn` degrees about z."""
        da, _ = self.step
        z = self.normal(a, b)
        x = self.base(a + da, b) - self.base(a - da, b)
        x = (x - z * x.dot(z)).normalized()
        y = self.base(a, b + self.step[1]) - self.base(a, b - self.step[1])
        y = (y - z * y.dot(z) - x * y.dot(x)).normalized()
        if turn:
            c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            x, y = x * c + y * s, y * c - x * s
        return self.at(a, b, h), x, y, z


class Tube(Field):
    """Round the axis A -> B: a = degrees from `ref`, b = 0 at A, 1 at B.
    `hand` -1 mirrors a, so a left limb is laid out like the right one."""
    NA = 90

    def __init__(self, bvh, A, B, ref, span=(-0.3, 1.3), swell=0.012, smooth=0.010, hand=1, reach=0.3, step=0.008):
        self.A, B = Vector(A), Vector(B)
        self.L = (B - self.A).length
        self.D = (B - self.A).normalized()
        f = Vector(ref) - self.D * Vector(ref).dot(self.D)
        self.f = f.normalized()
        self.s = self.D.cross(self.f) * hand
        self.b0, self.b1 = span
        self.NB = max(6, int((span[1] - span[0]) * self.L / step))
        R = np.full((self.NA, self.NB + 1), np.nan)
        for i in range(self.NA):
            r = self.out(i * 360 / self.NA, 0)
            for j in range(self.NB + 1):
                o = self.A + self.D * self.L * (self.b0 + (self.b1 - self.b0) * j / self.NB)
                hit = bvh.ray_cast(o + r * reach, -r, reach)
                if hit[0] is not None:
                    R[i, j] = reach - hit[3]
        # A ray that met nothing takes the nearest ring's value, then its ring's mean.
        for i in range(self.NA):
            ok = np.nonzero(~np.isnan(R[i]))[0]
            if len(ok):
                R[i] = np.interp(np.arange(self.NB + 1), ok, R[i, ok])
        R = np.where(np.isnan(R), np.nanmean(R, axis=0), R)
        r = float(np.median(R))
        ca, cb = 2 * math.pi * r / self.NA, step
        self.R = _blur(_dilate(R, max(1, round(swell / ca)), max(1, round(swell / cb))), smooth / ca, smooth / cb)
        self.step = (2.0, 0.004 / self.L)

    def out(self, a, b):
        a = math.radians(a)
        return self.f * math.cos(a) + self.s * math.sin(a)

    def radius(self, a, b):
        i, j = (a / 360 * self.NA) % self.NA, (b - self.b0) / (self.b1 - self.b0) * self.NB
        j = min(max(j, 0), self.NB - 1e-6)
        i0, j0 = int(i), int(j)
        fi, fj = i - i0, j - j0
        i1 = (i0 + 1) % self.NA
        R = self.R
        i0 %= self.NA
        return (R[i0, j0] * (1 - fi) + R[i1, j0] * fi) * (1 - fj) + (R[i0, j0 + 1] * (1 - fi) + R[i1, j0 + 1] * fi) * fj

    def base(self, a, b):
        return self.A + self.D * (self.L * b) + self.out(a, b) * self.radius(a, b)

    def along(self, p):
        return (Vector(p) - self.A).dot(self.D) / self.L


class Dome(Field):
    """Round a centre: a = degrees over the top from the front (0 front, 90
    up, 180 back), b = degrees off the middle toward `side`. `shape(d)` gives
    the radius along the unit direction d = (side, front, up)."""

    def __init__(self, centre, side, front, up, shape):
        self.C, self.x, self.y, self.z = Vector(centre), Vector(side), Vector(front), Vector(up)
        self.shape, self.step = shape, (1.0, 1.0)

    def local(self, a, b):
        a, b = math.radians(a), math.radians(b)
        return Vector((math.sin(b), math.cos(b) * math.cos(a), math.cos(b) * math.sin(a)))

    def out(self, a, b):
        d = self.local(a, b)
        return self.x * d.x + self.y * d.y + self.z * d.z

    def base(self, a, b):
        d = self.local(a, b)
        p = self.shape(d)
        return self.C + self.x * p.x + self.y * p.y + self.z * p.z


def box_shape(rx, ry, rz, p=2.4):
    """A rounded box's surface point along d."""
    def f(d):
        k = (abs(d.x / rx) ** p + abs(d.y / ry) ** p + abs(d.z / rz) ** p) ** (-1 / p)
        return d * k
    return f


# ---- parts ---------------------------------------------------------------------
# A plate's edge, (metres in from it, height): the wall ends in a chamfer.
PLAIN = ((0, -0.0016), (0.0018, 0.0))
LIP = ((0, -0.0008), (0.0065, 0.0), (0.0085, -0.0024))              # a raised rim round a lower field
STEP = ((0, -0.0008), (0.0085, 0.0), (0.0110, 0.0030))               # a rim with the field standing above it
PAD = ((0, -0.003), (0.0025, -0.001), (0.007, 0.0))                               # soft: cloth, rubber
THIN = ((0, 0.0),)


class Part:
    def __init__(self, name, bone, weigh=None):
        self.name, self.home, self.bone, self.weigh = name, bone, bone, weigh
        self.v, self.f, self.m, self.uv, self.on = [], [], [], [], []
        self.mats = []
        self.seed = sum(map(ord, name))

    # -- raw
    def mat(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def face(self, idx, mat, uv):
        self.f.append(tuple(idx))
        self.m.append(self.mat(mat))
        self.uv.append(uv)

    def verts(self, pts):
        k = len(self.v)
        self.v.extend(tuple(p) for p in pts)
        self.on += [self.bone] * (len(self.v) - k)          # set .bone between two plates to hang them on two bones, or on a
        #                                                    mix: ((bone, share), ...)
        return k

    @staticmethod
    def tile(mat):
        n = MATERIALS[mat][3]
        return (n or 256) / PX

    def shift(self):
        self.seed = (self.seed * 1103515245 + 12345) & 0x7fffffff
        return (self.seed >> 8) % 97 / 97.0

    # -- a plate on a field
    log = None

    def plate(self, F, *a, **k):
        n = self.tris()
        self._plate(F, *a, **k)
        if Part.log is not None:
            Part.log.append((self.tris() - n, self.name, a[:2]))
        return self

    def _plate(self, F, a, b, lift, thick=0.006, mat="plate", rim="trim", prof=PLAIN, inner=None, nu=4, nv=4,
              corner=0.0, shape=None, flange=None, bulge=None):
        """A sheet over a = (a0, a1) by b = (b0, b1), `lift` above the field's
        surface at its foot and `thick` higher at its face.
        prof: the edge's section. inner: (metres in, material) the field past
        that inset is made of. corner: metres cut off each corner, or four
        (a0b0, a1b0, a1b1, a0b1). shape(s, q) -> metres along (a, b) that move
        the outline, s and q 0..1. bulge(s, q) -> metres the whole sheet stands
        further out there (a keel, a flared cuff).
        flange: the edge turns this far in underneath; by default only where
        the plate stands on the body and not on another plate."""
        flange = (0.005 if lift < 0.0095 else 0) if flange is None else flange
        am, bm = (a[0] + a[1]) / 2, (b[0] + b[1]) / 2
        su, sv = F.scale(am, bm)
        W, H = abs(a[1] - a[0]) * su, abs(b[1] - b[0]) * sv
        cs = (corner,) * 4 if not isinstance(corner, tuple) else corner
        cs = tuple(min(c, 0.45 * min(W, H)) for c in cs)

        def lines(X, n, need):
            pts = [0.0, X]
            for d, _ in prof[1:]:
                if d < X * 0.46:
                    pts += [d, X - d]
            pts += need
            d = max((d for d, _ in prof), default=0)
            inner_ = [d + (X - 2 * d) * k / n for k in range(1, n)] if X > 2.2 * d else []
            for p in inner_:
                if min(abs(p - q) for q in pts) > 0.35 * X / n:
                    pts.append(p)
            out = []
            for p in sorted(pts):
                if not out or p - out[-1] > 0.0007:
                    out.append(p)
            out[-1] = X
            return out
        xs = lines(W, nu, [c for c in (cs[0], W - cs[1], W - cs[2], cs[3]) if 0.004 < c < W - 0.004])
        ys = lines(H, nv, [c for c in (cs[0], cs[1], H - cs[2], H - cs[3]) if 0.004 < c < H - 0.004])

        def height(d):
            for (d0, h0), (d1, h1) in zip(prof, prof[1:]):
                if d <= d1 + 1e-9:
                    return h0 + (h1 - h0) * max(0, (d - d0) / (d1 - d0))
            return prof[-1][1]
        n, m = len(xs), len(ys)
        P = [[None] * n for _ in range(m)]
        XY = [[None] * n for _ in range(m)]
        base = {}

        def spot(x, y):
            """Outline position in metres (from the a0, b0 corner)."""
            left = max(0, cs[0] - y, cs[3] - (H - y))
            right = max(0, cs[1] - y, cs[2] - (H - y))
            X = left + (W - left - right) * (x / W)
            Y = y
            if shape:
                dx, dy = shape(x / W, y / H)
                X, Y = X + dx, Y + dy
            return X, Y
        for j, y in enumerate(ys):
            for i, x in enumerate(xs):
                X, Y = spot(x, y)
                d = min(x, W - x, y, H - y)
                P[j][i] = F.at(a[0] + (a[1] - a[0]) * X / W, b[0] + (b[1] - b[0]) * Y / H, lift + thick + height(d) + (bulge(x / W, y / H) if bulge else 0))
                XY[j][i] = (X, Y, x, y)
        k = self.verts(p for row in P for p in row)
        e1, e2 = P[0][-1] - P[0][0], P[-1][0] - P[0][0]
        ccw = e1.cross(e2).dot(F.normal(am, bm)) > 0

        def put(idx, mt, uv):
            self.face(idx if ccw else idx[::-1], mt, uv if ccw else uv[::-1])
        web = lambda mt: MATERIALS[mt][4] == "web"
        ox, oy = self.shift(), self.shift()
        for j in range(m - 1):
            for i in range(n - 1):
                cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
                d = min(cx, W - cx, cy, H - cy)
                mt = mat
                for d0, name in inner or ():
                    if d > d0:
                        mt = name
                q = ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))
                T = self.tile(mt)
                if web(mt):
                    uv = [(XY[r][c][0] / T, ys[r] / H) if W >= H else (XY[r][c][1] / T, xs[c] / W) for r, c in q]
                elif d < min(BAND, 0.4 * min(W, H)) and d == min(cy, H - cy):
                    uv = [(XY[r][c][0] / T + ox, max(0.0, min(ys[r], H - ys[r])) / T) for r, c in q]
                elif d < min(BAND, 0.4 * min(W, H)):
                    uv = [(XY[r][c][1] / T + oy, max(0.0, min(xs[c], W - xs[c])) / T) for r, c in q]
                else:
                    z = min(1.0, (T - BAND) / H)
                    uv = [(XY[r][c][0] * z / T + ox, (BAND + ys[r] * z) / T) for r, c in q]
                put([k + r * n + c for r, c in q], mt, uv)
        # Wall and the flange that turns in under it.
        loop = [(0, i) for i in range(n)] + [(j, n - 1) for j in range(1, m)] + [(m - 1, i) for i in range(n - 2, -1, -1)] + [(j, 0) for j in range(m - 2, 0, -1)]
        foot, turn = [], []
        for r, c in loop:
            X, Y, x, y = XY[r][c]
            e = F.at(a[0] + (a[1] - a[0]) * X / W, b[0] + (b[1] - b[0]) * Y / H, lift + (bulge(x / W, y / H) if bulge else 0))
            foot.append(e)
            if flange:
                ix, iy = min(max(x, flange), W - flange), min(max(y, flange), H - flange)
                X, Y = spot(ix, iy)
                turn.append(F.at(a[0] + (a[1] - a[0]) * X / W, b[0] + (b[1] - b[0]) * Y / H, lift + (bulge(ix / W, iy / H) if bulge else 0)))
        kf = self.verts(foot)
        kt = self.verts(turn) if flange else 0
        T = self.tile(rim)
        L = len(loop)
        run = [0.0]
        for i in range(L):
            run.append(run[-1] + (foot[(i + 1) % L] - foot[i]).length)
        for i in range(L):
            i2 = (i + 1) % L
            top0, top1 = k + loop[i][0] * n + loop[i][1], k + loop[i2][0] * n + loop[i2][1]
            u0, u1 = run[i] / T, run[i + 1] / T
            put([kf + i, kf + i2, top1, top0], rim, [(u0, thick / T), (u1, thick / T), (u1, 0.001), (u0, 0.001)])
            if flange:
                put([kt + i, kt + i2, kf + i2, kf + i], rim, [(u0, (thick + flange) / T), (u1, (thick + flange) / T), (u1, thick / T), (u0, thick / T)])
        return self

    # -- solids on a frame
    def stack(self, fr, pts, rings, mat, cap=None, foot=False):
        """A convex outline `pts` (x, y) raised along the frame's z through
        `rings` of (inset, z): boxes, bolts, buckles, caps."""
        o, x, y, z = fr
        ccw = x.cross(y).dot(z) > 0
        hx, hy = max(abs(p[0]) for p in pts), max(abs(p[1]) for p in pts)
        n = len(pts)
        k = self.verts(o + x * (p[0] * (1 - i / hx)) + y * (p[1] * (1 - i / hy)) + z * h for i, h in rings for p in pts)
        run = [0.0]
        for i in range(n):
            q = pts[(i + 1) % n]
            run.append(run[-1] + math.hypot(q[0] - pts[i][0], q[1] - pts[i][1]))
        far = [0.0]
        for (i0, h0), (i1, h1) in zip(rings[::-1], rings[::-1][1:]):
            far.append(far[-1] + math.hypot(i1 - i0, h1 - h0))
        far = far[::-1]
        T, o1 = self.tile(mat), self.shift()

        def put(idx, mt, uv):
            self.face(idx if ccw else idx[::-1], mt, uv if ccw else uv[::-1])
        for r in range(len(rings) - 1):
            for i in range(n):
                j = (i + 1) % n
                u0, u1 = run[i] / T + o1, run[i + 1] / T + o1
                v0, v1 = min(far[r] / T, 0.99), min(far[r + 1] / T, 0.99)
                put([k + r * n + i, k + r * n + j, k + (r + 1) * n + j, k + (r + 1) * n + i], mat, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        cap = cap or mat
        T = self.tile(cap)
        top = len(rings) - 1
        s = min(1.0, (T - BAND) / (2 * hy))
        put([k + top * n + i for i in range(n)], cap, [(p[0] * s / T + o1, (BAND + (p[1] + hy) * s) / T) for p in pts])
        if foot:
            put([k + i for i in range(n)][::-1], mat, [(p[0] * s / T + o1, (BAND + (p[1] + hy) * s) / T) for p in pts][::-1])
        return self

    def box(self, fr, sx, sy, sz, mat, cut=0.004, edge=0.0015, cap=None, foot=False, taper=0.0, sink=0.0):
        x, y, c = sx / 2, sy / 2, min(cut, 0.45 * min(sx, sy))
        pts = [(x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c), (-x + c, -y), (x - c, -y)] if c > 0 else [(x, -y), (x, y), (-x, y), (-x, -y)]
        return self.stack(fr, pts, [(0, -sink), (taper, sz - edge), (taper + edge, sz)] if edge else [(0, -sink), (taper, sz)], mat, cap, foot)

    def disc(self, fr, r, h, mat, n=10, edge=0.001, cap=None, rings=None, sink=0.0):
        pts = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        return self.stack(fr, pts, rings or [(0, -sink), (0, h - edge), (edge, h)], mat, cap)

    def bolt(self, fr, r=0.004, h=0.0025, mat="metal"):
        """A bolt head with a dark socket."""
        return self.disc(fr, r, h, mat, 6, 0, "trim", [(0, -0.001), (r * 0.12, h), (r * 0.42, h * 0.8)])

    def buckle(self, fr, w, l, mat="metal"):
        """A ladder-lock buckle: a frame round a dark slot with a bar across it."""
        self.box(fr, l, w, 0.0045, mat, 0.003, 0.0012, sink=0.002)
        o, x, y, z = fr
        self.box((o + z * 0.0040, x, y, z), l * 0.62, w * 0.70, 0.0012, "trim", 0, 0.0004)
        self.box((o + z * 0.0045, x, y, z), l * 0.16, w * 0.80, 0.0026, mat, 0, 0.0008)
        return self

    # -- sweeps
    def loft(self, rings, mat, closed=True, ends=(False, False), size=None, flip=False, fade=False):
        """Skin over rows of points; a closed row wraps. ends: cap the first / last row."""
        n = len(rings[0])
        k = self.verts(p for r in rings for p in r)
        T = self.tile(mat)
        cs = [sum(r, Vector()) / n for r in rings]
        turn = (rings[0][1] - rings[0][0]).cross(rings[1][0] - rings[0][0])
        put_ = (lambda idx, uv: self.face(idx, mat, uv)) if (turn.dot(rings[0][0] - cs[0]) > 0) != flip else (lambda idx, uv: self.face(idx[::-1], mat, uv[::-1]))
        per = [0.0]
        big = max(rings, key=lambda r: sum((r[i] - r[i - 1]).length for i in range(n)))
        for i in range(n):
            per.append(per[-1] + (big[(i + 1) % n] - big[i]).length)
        web = MATERIALS[mat][4] == "web"
        run = [0.0]
        for r in range(len(rings) - 1):
            run.append(run[-1] + max((rings[r + 1][i] - rings[r][i]).length for i in range(n)))
        z = min(1.0, (T - BAND) / max(run[-1], 1e-6))
        o1 = self.shift()
        V = (lambda s: s / run[-1]) if web else (lambda s: (BAND + s * z) / T) if not fade else (lambda s: min(s, run[-1] - s) / T)
        for r in range(len(rings) - 1):
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                put_([k + r * n + i, k + r * n + j, k + (r + 1) * n + j, k + (r + 1) * n + i],
                     [(per[i] / T + o1, V(run[r])), (per[i + 1] / T + o1, V(run[r])), (per[i + 1] / T + o1, V(run[r + 1])), (per[i] / T + o1, V(run[r + 1]))])
        for e, r in ((ends[0], 0), (ends[1], len(rings) - 1)):
            if e:
                idx = [k + r * n + i for i in range(n)]
                uv = [((p - cs[r]).x / T + 0.5, BAND / T + abs((p - cs[r]).y + (p - cs[r]).z) / T % 0.6) for p in rings[r]]
                put_(idx[::-1] if r == 0 else idx, uv[::-1] if r == 0 else uv)
        return self

    def rod(self, path, r, mat, n=7, caps=True, up=None):
        """A round bar along `path`; r is one radius or one per point."""
        path = [Vector(p) for p in path]
        rs = r if isinstance(r, (list, tuple)) else [r] * len(path)
        rings, side = [], None
        for i, p in enumerate(path):
            d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            side = (side or Vector(up or ((1, 0, 0) if abs(d.x) < 0.8 else (0, 1, 0))))
            side = (side - d * side.dot(d)).normalized()
            w = d.cross(side)
            rings.append([p + (side * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n)) * rs[i] for k in range(n)])
        return self.loft(rings, mat, ends=(caps, caps))

    def strip(self, path, normals, w, t, mat="strap", bones=None):
        """A flat strap of width w and thickness t along `path`, its face to `normals`."""
        rows = []
        for i, p in enumerate(path):
            d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            z = (normals[i] - d * normals[i].dot(d)).normalized()
            x = d.cross(z)
            rows.append([p - x * w / 2, p - x * w / 2 + z * t, p + x * w / 2 + z * t, p + x * w / 2])
        k = len(self.v)
        for i, r in enumerate(rows):
            self.bone = bones[i] if bones else self.bone
            self.verts(r)
        self.bone = self.home if bones else self.bone
        T, s = self.tile(mat), 0.0
        for i in range(len(rows) - 1):
            s1 = s + (path[i + 1] - path[i]).length
            for c, (v0, v1) in enumerate(((0.02, 0.05), (0.05, 0.95), (0.95, 0.98))):
                self.face([k + i * 4 + c, k + i * 4 + c + 1, k + i * 4 + c + 5, k + i * 4 + c + 4], mat, [(s / T, v0), (s / T, v1), (s1 / T, v1), (s1 / T, v0)])
            s = s1
        for i, flip in ((0, False), (len(rows) - 1, True)):
            q = [k + i * 4 + c for c in range(4)]
            uv = [(0, 0.05), (0.03, 0.05), (0.03, 0.95), (0, 0.95)]
            self.face(q[::-1] if flip else q, mat, uv[::-1] if flip else uv)
        # The first long face decides the winding of all of them.
        first = len(self.f) - (len(rows) - 1) * 3 - 2
        a, b, c = (Vector(self.v[i]) for i in self.f[first + 1][:3])
        if (b - a).cross(c - a).dot(normals[0]) < 0:
            for q in range(first, len(self.f)):
                self.f[q], self.uv[q] = self.f[q][::-1], self.uv[q][::-1]
        return self

    # -- finish
    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def build(self, smooth=32):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(material(m))
        me.polygons.foreach_set("material_index", self.m)
        uv = me.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", [c for f in self.uv for p in f for c in p])
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        names = [self.home] + sorted(set(self.on) - {self.home}, key=str)
        tag = me.attributes.new("on", "INT", "POINT")
        tag.data.foreach_set("value", [names.index(b) for b in self.on])
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bm.to_mesh(me)
        bm.free()
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(smooth))
        ob["bone"] = self.home
        on = [names[d.value] for d in me.attributes["on"].data]
        me.attributes.remove(me.attributes["on"])
        for v in me.vertices:
            for bone, w in (self.weigh(v.co) if self.weigh else {on[v.index]: 1.0} if isinstance(on[v.index], str) else dict(on[v.index])).items():
                if w > 0:
                    g = ob.vertex_groups.get(bone) or ob.vertex_groups.new(name=bone)
                    g.add([v.index], w, "REPLACE")
        return ob
