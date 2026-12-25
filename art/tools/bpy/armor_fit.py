"""A body measured for armor: the fields plates are laid on (armor_kit.py) and
the few shapes that are lofted whole -- skull shell, neck seal, collar, shoe,
gaiter. One Fit a body; everything on it is worked out from that body's skin
and bones, so a recipe in armor_scout.py is written once for all of them.

A left limb is laid out as the mirror of the right one. Angles: torso 0 =
front; upper arm, forearm 0 = outer side, + toward the back; thigh and calf 0
= front, + outward; hand and finger 0 = back of the hand.
"""
import math
from functools import cached_property

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

from armor_kit import Dome, Field, Tube, box_shape

# What the belly lames hang on: they share the bend of the spine, or a soldier
# who leans back over the hips opens a gap at the belt and shuts one at the chest.
BELLY = {"abs_hi": (("spine_01", 0.15), ("spine_02", 0.6), ("spine_03", 0.25)),
         "abs_lo": (("pelvis", 0.2), ("spine_01", 0.5), ("spine_02", 0.3))}

SIDES = {"r": 1, "l": -1}
TRUNK = ("spine", "pelvis", "clavicle", "neck")


class Shoe(Field):
    """A shoe's upper over one foot: a = 0 outer side .. 90 top .. 180 inner side, b = 0 heel .. 1 toe."""

    def __init__(self, pts, s, grow=0.0):
        self.hand = s
        self.y0, self.y1 = min(p.y for p in pts) - 0.013 - grow, max(p.y for p in pts) + 0.014 + grow
        self.z0 = 0.020
        n, self.n = 24, 24
        rows = []
        for i in range(n + 1):
            y = self.y0 + (self.y1 - self.y0) * i / n
            near = [p for p in pts if abs(p.y - y) < 0.016] or [min(pts, key=lambda p: abs(p.y - y))]
            rows.append((min(p.x for p in near), max(p.x for p in near), max(p.z for p in near)))
        soft = lambda k: [sum(rows[min(max(i + d, 0), n)][k] * w for d, w in ((-2, 1), (-1, 2), (0, 3), (1, 2), (2, 1))) / 9 for i in range(n + 1)]
        lo, hi, top = soft(0), soft(1), soft(2)
        self.cx = [(a + b) / 2 for a, b in zip(lo, hi)]
        self.w = [(b - a) / 2 + 0.011 + grow for a, b in zip(lo, hi)]
        self.h = [max(t + 0.012 + grow, 0.062 + grow) for t in top]
        self.step = (3.0, 0.01)

    def out(self, a, b):
        a = math.radians(a)
        return Vector((math.cos(a) * self.hand, 0.0, math.sin(a)))

    def base(self, a, b):
        L = self.y1 - self.y0
        t = min(max(b, 0), 1)
        i = min(int(t * self.n), self.n - 1)
        f = t * self.n - i
        g = lambda q: q[i] * (1 - f) + q[i + 1] * f
        # Both ends round off; the toe box comes down as it does.
        toe, heel = max(0.0, 1 - (1 - b) * L / 0.062), max(0.0, 1 - b * L / 0.034)
        kw = math.sqrt(max(0.0, 1 - toe ** 2.4)) * math.sqrt(max(0.0, 1 - heel ** 2.6))
        kh = max(0.0, 1 - 0.60 * toe ** 2.2) * max(0.0, 1 - 0.10 * heel ** 2)
        if b <= 0 or b >= 1:
            kw = max(kw, 0.02)
        a = math.radians(a)
        c, s = math.cos(a), math.sin(a)
        e = 2 / 2.7
        x = math.copysign(abs(c) ** e, c) * g(self.w) * max(kw, 0.02) * self.hand
        z = math.copysign(abs(s) ** e, s) * (g(self.h) - self.z0) * kh
        return Vector((g(self.cx) + x, self.y0 + L * b, self.z0 + z))


class Fit:
    def __init__(self, body, eye, swell=0.014, chest=0.016, shipped=None):
        """`body` = armor.py's Body (the undecimated mesh, its rig, each face's
        bone). swell: how far the greatest radius reaches; chest: the same for
        the torso (a big bust needs more, or a plate follows it in underneath).
        shipped: the body's GLB as the game draws it, for what is worn as skin."""
        self.body, self.eye, self.swell, self.chest, self.shipped = body, eye, swell, chest, shipped
        self.V = [v.co.copy() for v in body.obj.data.vertices]
        self.pelvis = body.bone("pelvis")[0]

    def head_of(self, bone):
        return self.body.bone(bone)[0]

    def skin(self, *names, where=None):
        """A ray target of the faces whose bone starts with one of `names`."""
        keep = self.body.faces(lambda c, b: b.startswith(names) and (where is None or where(c)))
        return BVHTree.FromPolygons(self.V, [tuple(self.body.obj.data.polygons[i].vertices) for i in keep])

    def points(self, *names, where=None):
        keep = self.body.faces(lambda c, b: b.startswith(names) and (where is None or where(c)))
        return [self.V[k] for k in {v for i in keep for v in self.body.obj.data.polygons[i].vertices}]

    def sides(self, make):
        return {d: make(d, s) for d, s in SIDES.items()}

    # -- torso
    @cached_property
    def waist(self):
        """The belt's line: the torso again, close to the skin."""
        return self.trunk(0.016)

    @cached_property
    def torso(self):
        return self.trunk(self.chest)

    def trunk(self, swell):
        """b = 0 at the pelvis bone, 1 at the neck's foot."""
        neck = self.head_of("neck_01").z
        ring = self.points("spine_03", "spine_02")
        y = (min(p.y for p in ring) + max(p.y for p in ring)) / 2
        F = Tube(self.skin(*TRUNK, "thigh"), (0, y, self.pelvis.z), (0, y, neck), (0, 1, 0), (-0.25, 1.05), swell, max(0.014, 0.75 * swell), reach=0.35)
        # Both halves alike: a sheet is not cut to one shoulder blade.
        R = F.R
        for i in range(1, F.NA // 2):
            R[i] = R[-i] = R[[i, -i]].max(0)
        return F

    def over_shoulder(self, x, lift, n=9, h=0.0135, edge=None, tail=0.80, back=None, tuck=0.0, front=(0.80,)):
        """A strap's way over the shoulder from chest to back at `x`: points and outward normals.
        `edge` is the height where it leaves a plate it is fixed on top of, `h` above the skin; `tail` how low it ends on the back, `back` at which x; `tuck` how much lower its two ends lie, to run in under what they hold; `front` the heights it passes on the chest, lowest first."""
        back = x if back is None else back
        F = self.torso
        tree = self.skin(*TRUNK, "upperarm")
        r = lambda front, b=0.80, h=h: F.at(math.degrees(math.atan2(-(x if front else back), 1e-6 + abs(F.base(0 if front else 180, b).y - F.A.y))) * (1 if front else -1) + (0 if front else 180), b, h)
        f, b = r(True, front[-1], h - tuck * (len(front) == 1)), r(False, tail, h - tuck)
        path, top = [], []
        for i in range(n):
            t = i / (n - 1)
            y = f.y + (b.y - f.y) * (0.5 - 0.5 * math.cos(math.pi * t))
            zs = [hit[0].z for dy in (-0.02, 0, 0.02) for dx in (-0.012, 0.012) if (hit := tree.ray_cast(Vector((x + dx, y + dy, 2.5)), Vector((0, 0, -1))))[0]]
            z = max(zs) if zs else f.z
            top.append(Vector((x + (back - x) * t, y, z + lift)))
        path = [f] + top[1:-1] + [b]
        if edge:                                        # taut: it spans the hollows, as the hull of what it lies on
            path, way = [], [f, r(True, edge)] + top[1:-1] + [r(False, edge), b]
            for q in way:
                while len(path) > 1 and (path[-1].y - path[-2].y) * (q.z - path[-1].z) - (path[-1].z - path[-2].z) * (q.y - path[-1].y) <= 0:
                    path.pop()
                path.append(q)
        else:
            for _ in range(3):
                path = [path[0]] + [(path[i - 1] + path[i] * 2 + path[i + 1]) / 4 if i in (1, len(path) - 2) else Vector(path[i]) for i in range(1, len(path) - 1)] + [path[-1]]
        nrm = []
        for i in range(len(path)):
            d = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
            nrm.append(Vector((0, d.z, -d.y)).normalized() * (1 if d.y < 0 else -1))
        low = [r(True, q, h - tuck * (i == 0)) for i, q in enumerate(front[:-1])]
        side = math.degrees(math.atan2(-x, abs(F.base(0, 0.80).y - F.A.y)))
        return low + path, [F.normal(side, q) for q in front[:-1]] + nrm

    @cached_property
    def neck(self):
        """The oval a collar stands on: (middle y, half width, half depth)."""
        c = self.head_of("neck_01")
        pts = [q for q in self.points("neck") if 0.015 < q.z - c.z < 0.05]
        ys = [q.y for q in pts]
        return (max(ys) + min(ys)) / 2, max(abs(q.x) for q in pts) + 0.016, (max(ys) - min(ys)) / 2 + 0.016

    def collar(self, p, mat, lining, rise=0.0, thick=0.0):
        """A standing collar round the neck, lower at the throat."""
        cy, rx, ry = self.neck
        top = self.eye - 0.150 + rise

        def ring(g, z, dip):
            return [Vector((math.sin(t) * (rx + g), cy + math.cos(t) * (ry + g), z - dip * (0.5 + 0.5 * math.cos(t)) + 0.012 * abs(math.sin(t)))) for t in (2 * math.pi * k / 24 for k in range(24))]
        p.loft([ring(0.030 + thick, top - 0.062, 0.055), ring(0.016 + thick, top - 0.030, 0.040), ring(0.0125 + thick, top - 0.004, 0.028), ring(0.0105 + thick * 0.7, top, 0.028)], mat, fade=True)
        p.loft([ring(0.0105 + thick * 0.7, top, 0.028), ring(0.004, top - 0.001, 0.028), ring(0.001, top - 0.006, 0.028), ring(0.001, top - 0.050, 0.045)], lining)

    # -- head
    @cached_property
    def head(self):
        pts = self.points("head", where=lambda c: c.z > self.eye - 0.12)
        lo = Vector(min(p[i] for p in pts) for i in range(3))
        hi = Vector(max(p[i] for p in pts) for i in range(3))
        c, r = (lo + hi) / 2, (hi - lo) / 2 + Vector((0.021, 0.022, 0.022))
        self.cut = self.eye - 0.128                     # the helmet's lower rim at the front
        box = box_shape(r.x, r.y, r.z, 2.35)

        def shape(d):
            q = box(d)
            t = max(0.0, -q.z / r.z)
            q.x *= 1 - 0.20 * t ** 1.5                   # jaw narrower than the brow
            if q.y > 0:
                q.y *= 1 + 0.05 * t                      # and a little forward
            else:
                q.y *= 1 - 0.10 * t
            q.z = max(q.z, self.cut - c.z - 0.016 * max(0.0, -q.y / r.y))
            return q
        # Grown until the whole head is inside.
        need = 1.0
        for p in pts:
            d = p - c
            if d.length > 1e-4 and p.z > self.cut + 0.01:
                need = max(need, (d.length + 0.005) / shape(d.normalized()).length)
        self.skull_c, self.skull_r = c, r * need
        return Dome(c, (1, 0, 0), (0, 1, 0), (0, 0, 1), lambda d: shape(d) * need)

    def skull(self, p, mat, n=22, m=11):
        """The dark shell under every helmet plate, closed at the neck."""
        F = self.head
        rows = [[F.base(360 * i / n, -87 + 174 * j / m) for i in range(n)] for j in range(m + 1)]
        p.loft(rows, mat, ends=(True, True))

    def ear(self, s, h=0.0):
        """The frame of an ear hub: x forward, y up, z out."""
        F = self.head
        o = F.base(0, 90 * s)
        return o + F.x * s * h, F.y, F.z, F.x * s

    def neck_seal(self, p, ring="metal", mat="boot"):
        """A ribbed rubber neck under the helmet and the ring that clamps it."""
        F = self.head
        c = self.skull_c
        zf = self.cut
        k = 0.76
        rx, ry = self.skull_r.x * k, self.skull_r.y * k

        def row(g, dz):
            return [Vector((math.sin(t) * (rx + g), c.y - 0.016 + math.cos(t) * (ry + g), zf + dz - 0.016 * (0.5 - 0.5 * math.cos(t)))) for t in (2 * math.pi * i / 24 for i in range(24))]
        p.loft([row(0.004, 0.006), row(0.009, -0.001), row(0.007, -0.006), row(0.000, -0.007)], ring)
        p.loft([row(0.001, -0.004), row(-0.004, -0.010), row(-0.001, -0.014), row(-0.006, -0.019), row(-0.004, -0.023), row(-0.012, -0.024)], mat)

    # -- arms
    @cached_property
    def arm(self):
        tree = {d: self.skin("upperarm_" + d, "lowerarm_" + d) for d in SIDES}
        return self.sides(lambda d, s: Tube(tree[d], self.head_of("upperarm_" + d), self.head_of("lowerarm_" + d), (s, 0, 0.6), (0.2, 1.1), self.swell, 0.012, s, 0.16))

    @cached_property
    def fore(self):
        return self.sides(lambda d, s: Tube(self.skin("lowerarm_" + d, "hand_" + d), self.head_of("lowerarm_" + d), self.head_of("hand_" + d), (s, 0, 0.6), (0.05, 1.12), self.swell, 0.010, s, 0.12))

    @cached_property
    def shoulder(self):
        """A dome over the shoulder joint: a = 0 down the arm, 90 outward, 180 up toward the neck; b across, front to back."""
        out = {}
        for d, s in SIDES.items():
            c, e = self.head_of("upperarm_" + d), self.head_of("lowerarm_" + d)
            D = (e - c).normalized()
            Y = Vector((0, 1, 0))
            Y = (Y - D * Y.dot(D)).normalized()
            U = D.cross(Y)
            U = U if U.x * s > 0 else -U
            pts = [q - c for q in self.points("upperarm_" + d, "clavicle_" + d) if (q - c).dot(U) > 0 and -0.075 < (q - c).dot(D) < 0.10]
            mid = (max(q.dot(Y) for q in pts) + min(q.dot(Y) for q in pts)) / 2
            c = c + Y * mid
            pts = [q - Y * mid for q in pts]
            ry = max(abs(q.dot(Y)) for q in pts) + 0.006
            ru = max(q.dot(U) for q in pts) + 0.006
            down, over = box_shape(ry, 0.135, ru, 2.3), box_shape(ry, 0.085, ru, 2.2)
            f = lambda v, down=down, over=over: (down if v.y > 0 else over)(v)      # long down the arm, close over the top
            k = max(q.length / f(Vector((q.dot(Y), q.dot(D), q.dot(U))).normalized()).length for q in pts if q.length > 0.02)
            k = max(1.0, k + 0.02)
            out[d] = Dome(c, Y, D, U, lambda v, f=f, k=k: f(v) * k)
        return out

    @cached_property
    def back_of_hand(self):
        """Per side: (along the hand, out of its back)."""
        out = {}
        for d in SIDES:
            w, i, p, m = (self.head_of(b + d) for b in ("hand_", "index_01_", "pinky_01_", "middle_01_"))
            n = (m - w).cross(p - i).normalized()
            out[d] = n if n.dot(Vector((0, 0.3, 1))) > 0 else -n
        return out

    @cached_property
    def hand(self):
        def make(d, s):
            w, i, p, m = (self.head_of(b + d) for b in ("hand_", "index_01_", "pinky_01_", "ring_01_"))
            end = (i + p) / 2
            n = self.back_of_hand[d]
            # The axis runs under the palm, so the back of the hand is laid out broad and flat.
            low = n * -0.035
            return Tube(self.skin("hand_" + d, "index_01_" + d, "middle_01_" + d, "ring_01_" + d, "pinky_01_" + d), w + low, end + low, n, (-0.1, 1.2), 0.006, 0.007, s, 0.14, 0.005)
        return self.sides(make)

    def fingers(self, d):
        """(bone, field) of the first two bones of every finger and the thumb's last two."""
        out = []
        n = self.back_of_hand[d]
        for f in ("index", "middle", "ring", "pinky", "thumb"):
            for k in ((1, 2) if f != "thumb" else (2,)):
                a, b = f"{f}_0{k}_{d}", f"{f}_0{k + 1}_{d}"
                A, B = self.head_of(a), self.head_of(b)
                # The bone does not run down the middle of the finger on every body.
                D = (B - A).normalized()
                ring = [q - A for q in self.points(a)]
                off = sum((q - D * q.dot(D) for q in ring), Vector()) / len(ring)
                A, B = A + off, B + off
                up = n if f != "thumb" else n * 0.7 + (A - self.head_of("pinky_01_" + d)).normalized() * 0.7
                out.append((a, Tube(self.skin(a), A, B, up, (0.0, 1.0), 0.003, 0.003, SIDES[d], 0.03, 0.003)))
        return out

    @cached_property
    def worn_skin(self):
        """The meshes the game draws for this body's head, chest and arms, seams closed: points, their weights, faces. The thinned body for the base build, which ships none."""
        old = set(bpy.data.objects)
        if self.shipped:
            bpy.ops.import_scene.gltf(filepath=self.shipped)
            obs = sorted((o for o in bpy.data.objects if o not in old and o.type == "MESH" and o.name.split(".")[0] in ("head", "chest", "arms")), key=lambda o: o.name)
        else:
            ob = self.body.obj.copy()
            ob.modifiers.clear()
            bpy.context.scene.collection.objects.link(ob)
            ob.modifiers.new("thin", "DECIMATE").ratio = 0.45
            obs = [ob]
        at, V, W, F = {}, [], [], []
        for ob in obs:
            me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data if not self.shipped else ob.data
            names = [g.name for g in ob.vertex_groups]
            index = []
            for v in me.vertices:
                q = ob.matrix_world @ v.co
                key = tuple(round(c, 5) for c in q)
                if key not in at:
                    at[key] = len(V)
                    V.append(q)
                    w = {}
                    for g in v.groups:                      # a twist bone's share goes back to its arm: armor.py deals it out again
                        b = names[g.group]
                        b = b[:8] + b[-2:] if b.startswith(("lowerarm", "upperarm")) else b
                        if g.weight > 0 and b in self.body.rig.data.bones:
                            w[b] = w.get(b, 0) + g.weight
                    W.append(w)
                index.append(at[key])
            F += [tuple(index[i] for i in f.vertices) for f in me.polygons]
        for o in set(bpy.data.objects) - old:
            bpy.data.objects.remove(o, do_unlink=True)
        return V, W, [f for f in F if len(set(f)) == len(f)]

    def lining(self, p, inside, mat, lift, axes, hem=True):
        """Cloth cut from the skin the game draws where `inside(point, weights)` > 0, `lift` larger,
        bending with the same weights, so no skin comes through it. hem: cut through the faces on
        the border, for an even edge; without it only whole faces are taken."""
        V, W, F = self.worn_skin
        V, W = list(V), list(W)
        at = [inside(q, w) if w else -1.0 for q, w in zip(V, W)]
        cut = {}

        def border(i, j):
            i, j = min(i, j), max(i, j)
            if (i, j) not in cut:
                t = at[i] / (at[i] - at[j])
                cut[i, j] = len(V)
                V.append(V[i].lerp(V[j], t))
                mix = {b: W[i].get(b, 0) * (1 - t) + W[j].get(b, 0) * t for b in {**W[i], **W[j]}}
                W.append(dict(sorted(mix.items(), key=lambda x: -x[1])[:4]))
            return cut[i, j]
        if hem:
            F = [[k for i, j in zip(f, f[1:] + f[:1]) for k in (([i] if at[i] > 0 else []) + ([border(i, j)] if (at[i] > 0) != (at[j] > 0) else []))]
                 for f in F if any(at[i] > 0 for i in f)]
        else:
            F = [f for f in F if all(at[i] > 0 for i in f)]
        F = [t for f in F for t in ([f] if len(f) == 3 else [(f[0], f[k], f[k + 1]) for k in range(1, len(f) - 1)])] if hem else F
        N = {}
        for f in F:
            for a, i, b in zip(f[-1:] + f[:-1], f, f[1:] + f[:1]):
                n = (V[b] - V[i]).cross(V[a] - V[i])
                if n.length > 0:
                    N[i] = N.get(i, Vector()) + n.normalized() * (V[b] - V[i]).angle(V[a] - V[i], 0)
        new = {}
        for i, n in N.items():
            p.bone = tuple(W[i].items())
            new[i] = p.verts([V[i] + n.normalized() * lift])
        p.bone = p.home
        size = p.tile(mat)
        for f in F:
            if any(i not in new for i in f):
                continue
            n = (V[f[1]] - V[f[0]]).cross(V[f[2]] - V[f[0]])
            u, v = [a for k, a in enumerate(axes) if k != max(range(3), key=lambda k: abs(n.dot(axes[k])))]
            p.face([new[i] for i in f], mat, [(V[i].dot(u) / size, V[i].dot(v) / size) for i in f])

    def gaiter(self, p, mat="boot"):
        """A sleeve round the neck, from inside the helmet to the neck's foot: when the head tips
        away from the collar, this is what shows."""
        self.head                                               # sets the cut
        top, (cy, rx, ry) = self.cut + 0.012, self.neck

        def on(q, w):
            # Down to where a collar hides it, lower at the throat, and no wider than the collar.
            low = q.z - (self.eye - 0.204 - 0.040 * max(0.0, min(1.0, (q.y - cy) / ry)))
            wide = 1 - math.hypot(q.x / (rx + 0.024), (q.y - cy) / (ry + 0.024))
            return min(low, top - q.z, max(q.z - (self.eye - 0.165), wide * rx))
        self.lining(p, on, mat, 0.0025, (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))))

    def armscye(self, p, d, mat="boot", a=(50, 134), b=54):
        """The padding under a shoulder's lames, a dome's degrees `a` by -b..b: a raised arm fans
        the lames out, and this shows between them."""
        D = self.shoulder[d]

        def on(q, w):
            r = q - D.C
            if r.length < 0.02 or q.x * SIDES[d] < 0:
                return -1.0
            up = math.degrees(math.atan2(r.dot(D.z), r.dot(D.y)))
            return min(up - a[0], a[1] - up, b - abs(math.degrees(math.asin(r.dot(D.x) / r.length)))) / 100
        self.lining(p, on, mat, 0.0025, (D.x, D.y, D.z))

    def glove(self, p, d, mat="glove", lift=0.0025):
        """A glove over the whole hand: the hand the game draws, a little larger, bending with the same weights, so no skin comes through."""
        A, H = self.fore[d], self.hand[d]
        tip = ("hand", "index", "middle", "ring", "pinky", "thumb")
        on = lambda q, w: (b := max(w, key=w.get)).endswith("_" + d) and (b.startswith(tip) or b.startswith("lowerarm") and A.along(q) > 0.86)
        self.lining(p, on, mat, lift, H.frame(0, 0.5)[1:], hem=False)

    def ride(self, p, k, share):
        """The points of `p` from the k-th on move `share(point)` with the skin under them, the rest with their own bone."""
        for i in range(k, len(p.v)):
            t = min(max(share(Vector(p.v[i])), 0), 1)
            own = {p.on[i]: 1.0} if isinstance(p.on[i], str) else dict(p.on[i])
            mix = {b: w * (1 - t) for b, w in own.items()}
            for b, w in self.of_skin(p.v[i]).items():
                mix[b] = mix.get(b, 0) + w * t
            top = sorted(mix.items(), key=lambda x: -x[1])[:4]
            p.on[i] = tuple((b, w / sum(y for _, y in top)) for b, w in top)

    def shoulder_strap(self, p, path, nrm, w, t, mat, fast=0, soft=0.0):
        """A strap laid along `over_shoulder`: its ends hold to the plates, its top moves with the shoulder.
        fast: so many points at either end lie riveted on a plate and move only with it.
        soft: below this height it lies on the bare chest and moves as the skin does."""
        k = len(p.v)
        p.strip(path, nrm, w, t, mat)
        y0, y1 = path[max(fast - 1, 0)].y, path[-max(fast, 1)].y
        self.ride(p, k, lambda q: 1 if q.z < soft else math.sin(math.pi * min(max((q.y - y0) / (y1 - y0), 0), 1)) * 3)

    def flank(self, q, front=66, back=132, soft=16):
        """`ride` for a strap round the ribs: firm where the breast and back plates hold it."""
        a = abs(math.degrees(math.atan2(q.x, q.y - self.torso.A.y)))
        return min((a - front) / soft, (back - a) / soft)

    @cached_property
    def of_skin(self):
        """Weights for a part that moves exactly as the skin under it: the nearest point's of the body."""
        names = [g.name for g in self.body.obj.vertex_groups]
        tree = KDTree(len(self.V))
        for i, v in enumerate(self.V):
            tree.insert(v, i)
        tree.balance()
        deform = {b.name for b in self.body.rig.data.bones}
        def w(p):
            got = {names[g.group]: g.weight for g in self.body.obj.data.vertices[tree.find(p)[1]].groups if g.weight > 0 and names[g.group] in deform}
            top = sorted(got.items(), key=lambda x: -x[1])[:4]
            return {b: x / sum(y for _, y in top) for b, x in top}
        return w

    # -- legs
    def hang(self, a, b, drop=0.055):
        """A frame for what hangs on the belt: its back lies along the hip, not out in the air."""
        F = self.waist
        o, _, _, z = F.frame(a, b, 0.013)
        y = (o - F.at(a, b - drop / F.L, 0.010)).normalized()
        x = y.cross(z).normalized()
        return o, x, y, x.cross(y)

    @cached_property
    def thigh(self):
        return self.sides(lambda d, s: Tube(self.skin("thigh_" + d, "pelvis", where=lambda c: c.x * s > 0), self.head_of("thigh_" + d), self.head_of("calf_" + d), (0.35 * s, 1, 0), (0.05, 1.0), self.swell, 0.014, s, 0.20))

    @cached_property
    def calf(self):
        return self.sides(lambda d, s: Tube(self.skin("calf_" + d, "thigh_" + d, "foot_" + d), self.head_of("calf_" + d), self.head_of("foot_" + d), (0.12 * s, 1, 0), (-0.2, 1.02), self.swell, 0.012, s, 0.16))

    @cached_property
    def shoe(self):
        return self.sides(lambda d, s: Shoe(self.points("foot_" + d, "ball_" + d), s))

    def flex(self, d):
        """A boot's weights: the toes bend at the ball, the gaiter between foot and shin."""
        ball, ank = self.head_of("ball_" + d), self.head_of("foot_" + d)

        def w(p):
            if p.z > ank.z + 0.005:
                t = min(1.0, (p.z - ank.z - 0.005) / 0.045)
                t = t * t * (3 - 2 * t)
                return {"calf_" + d: t, "foot_" + d: 1 - t}
            t = min(max((p.y - ball.y + 0.012) / 0.03, 0), 1)
            return {"ball_" + d: t, "foot_" + d: 1 - t}
        return w

    def upper(self, p, d, mat, m=11):
        S = self.shoe[d]
        bs = (0, 0.012, 0.04, 0.09, 0.16, 0.25, 0.36, 0.48, 0.60, 0.70, 0.78, 0.86, 0.92, 0.965, 0.99, 1.0)
        rows = [[S.base(180 * i / m, b) for i in range(m + 1)] for b in bs]
        p.loft(rows, mat, closed=False, flip=False)

    def sole(self, p, d, mat):
        """A welted sole: heel block, arch, lugs, toes turned up a little."""
        S = self.shoe[d]
        L = S.y1 - S.y0
        rows = []
        bs = (-0.012, 0.0, 0.03, 0.09, 0.18, 0.28, 0.31, 0.40, 0.44, 0.55, 0.66, 0.76, 0.85, 0.92, 0.965, 0.995, 1.016)
        for b in bs:
            t = min(max(b, 0.004), 0.996)
            l, r = S.base(180, t), S.base(0, t)
            c, w = (l.x + r.x) / 2, abs(r.x - l.x) / 2 + 0.006
            if b < 0 or b > 1:
                w *= 0.80
            y = S.y0 + L * b
            zb = 0.012 if 0.29 < b < 0.42 else 0.0
            zb += 0.010 * max(0.0, (b - 0.80) / 0.216) ** 2
            rows.append([Vector((c - w, y, zb)), Vector((c + w, y, zb)), Vector((c + w, y, 0.0185)), Vector((c + w - 0.003, y, 0.0215)), Vector((c - w + 0.003, y, 0.0215)), Vector((c - w, y, 0.0185))])
        p.loft(rows, mat, ends=(True, True))
        for b in (0.06, 0.13, 0.20, 0.50, 0.58, 0.66, 0.74, 0.82):      # lugs along both edges
            for a, s in ((0, S.hand), (180, -S.hand)):
                q = S.base(a, b)
                o = Vector((q.x + s * 0.0045, q.y, 0.0085))
                p.box((o, Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((s, 0, 0))), 0.012, 0.014, 0.0045, mat, 0.002, 0.0015)

    def shaft(self, p, d, mat, top, lift=0.0065, n=20):
        """The gaiter from the instep up the shin to `top` (0 knee .. 1 ankle), with a padded cuff."""
        C = self.calf[d]
        ring = lambda b, h: [C.at(360 * i / n, b, h) for i in range(n)]
        rows = [ring(1.015, lift + 0.002)]
        for k, b in enumerate((0.985, 0.968, 0.951, 0.934, 0.917, 0.900)):      # bellows at the ankle
            rows.append(ring(b, lift + (0.0025 if k % 2 == 0 else -0.0005)))
        rows += [ring(0.84, lift), ring(0.78, lift), ring(top + 0.035, lift)]
        p.loft(rows, mat)
        p.loft([ring(top + 0.040, lift), ring(top + 0.032, lift + 0.0045), ring(top + 0.006, lift + 0.0045), ring(top, lift), ring(top + 0.006, 0.001)], "trim" if mat == "boot" else mat)

    def ankle(self, d, a):
        """A frame on the outer (0) or inner (180) ankle bone."""
        c = self.head_of("foot_" + d)
        pts = [q for q in self.points("foot_" + d, "calf_" + d) if abs(q.z - c.z) < 0.02]
        s = SIDES[d] * (1 if a == 0 else -1)
        x = max(q.x * s for q in pts) * s
        return Vector((x + s * 0.008, c.y, c.z)), Vector((0, s, 0)), Vector((0, 0, 1)), Vector((s, 0, 0))
