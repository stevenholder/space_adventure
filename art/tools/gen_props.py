#!/usr/bin/env python3
"""Generate the world props the Quaternius kits have nothing for.

One file, in the style of gen_nodes.py:

    props/bones.glb        prop.bones         skull, ribs, long bones

The rocks, the loot crate, the drums, the generator and the dish moved to
the kits in Phase 25 (tools/bpy/props_vendor.py composes them; `npm run
props:vendor`), so this script no longer writes them.

Contract (art/README.md): base at the origin, up +Y, faces -Z, flat-shaded
vertex colours under one white double-sided material.

Deterministic: no rng, no clock.
"""
from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb import Node, box, cap, icosphere, out_path, tube, write_glb  # noqa: E402
from gen_nodes import MATERIALS, _rot_z, outward, shift, xform  # noqa: E402

# ---- palette ---------------------------------------------------------------
RUBBER = (0.10, 0.10, 0.11)
BONE = (0.86, 0.82, 0.70)
BONE_DARK = (0.62, 0.57, 0.47)


# ---- shapes ----------------------------------------------------------------
def ring(cx, y, cz, r, sides, phase=0.0):
    return [(cx + r * math.cos(phase + 2 * math.pi * i / sides), y,
             cz + r * math.sin(phase + 2 * math.pi * i / sides)) for i in range(sides)]


def cyl(cx, y0, cz, r, h, sides, col, top=None, bottom=None):
    """Vertical cylinder from y0 to y0 + h, capped."""
    a, b = ring(cx, y0, cz, r, sides), ring(cx, y0 + h, cz, r, sides)
    t = tube(a, b, col)
    t += cap(b, (cx, y0 + h, cz), (0, 1, 0), top or col)
    t += cap(a, (cx, y0, cz), (0, -1, 0), bottom or col)
    return outward(t, (cx, y0 + h / 2, cz))


def cyl_x(cx, cy, cz, r, w, sides, col, cap_col=None):
    """Cylinder lying along X (a wheel, a fallen drum), centred."""
    t = cyl(0, -w / 2, 0, r, w, sides, col, cap_col, cap_col)
    return shift(xform(t, lambda p: _rot_z(p, math.pi / 2)), cx, cy, cz)


def beam(p0, p1, thick, col):
    """A square strut from p0 to p1 (a box along Y, turned onto the segment)."""
    d = [p1[i] - p0[i] for i in range(3)]
    ln = math.sqrt(sum(v * v for v in d))
    d = [v / ln for v in d]
    t = box(0, ln / 2, 0, thick, ln, thick, col)
    ax = (d[2], 0.0, -d[0])                       # (0,1,0) x d
    s_ = math.sqrt(ax[0] ** 2 + ax[2] ** 2)
    if s_ > 1e-9:
        k = (ax[0] / s_, 0.0, ax[2] / s_)
        c, s2 = d[1], s_                           # cos, sin of the turn

        def rot(p):                                # Rodrigues about unit k
            kx, ky, kz = k
            dot = kx * p[0] + ky * p[1] + kz * p[2]
            cr = (ky * p[2] - kz * p[1], kz * p[0] - kx * p[2], kx * p[1] - ky * p[0])
            return tuple(p[i] * c + cr[i] * s2 + k[i] * dot * (1 - c) for i in range(3))
        t = xform(t, rot)
    return shift(t, *p0)


# ---- bones -----------------------------------------------------------------
def bones():
    t = []
    V, F = icosphere(1.0, 0)
    skull = [tuple((V[i][0] * 0.11, V[i][1] * 0.09 + 0.09, V[i][2] * 0.13 - 0.05) for i in f) + (BONE,) for f in F]
    t += shift(outward(skull, (0, 0.09, -0.05)), 0.22, 0, -0.10)
    t += box(0.22, 0.10, -0.20, 0.035, 0.025, 0.01, RUBBER)          # eye sockets
    t += box(0.22, 0.04, -0.17, 0.14, 0.035, 0.06, BONE_DARK)        # jaw
    for i in range(5):                                               # ribs: arcs of three segments
        z = -0.12 + i * 0.06
        for (x0, y0, x1, y1) in ((-0.30, 0.02, -0.22, 0.14), (-0.22, 0.14, -0.08, 0.17), (-0.08, 0.17, 0.0, 0.06)):
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            ln = math.hypot(x1 - x0, y1 - y0)
            seg = box(0, 0, 0, ln, 0.02, 0.02, BONE)
            seg = xform(seg, lambda p, a=math.atan2(y1 - y0, x1 - x0): _rot_z(p, a))
            t += shift(seg, mx - 0.05, my, z)
    t += box(-0.10, 0.02, 0.0, 0.03, 0.03, 0.34, BONE_DARK)          # spine
    for (x, z, a) in ((0.05, 0.22, 0.4), (-0.30, 0.20, -0.7)):       # long bones with knobs
        lb = box(0, 0.025, 0, 0.36, 0.03, 0.03, BONE)
        lb += box(-0.18, 0.03, 0, 0.05, 0.05, 0.05, BONE_DARK) + box(0.18, 0.03, 0, 0.05, 0.05, 0.05, BONE_DARK)
        lb = xform(lb, lambda p, a=a: (p[0] * math.cos(a) - p[2] * math.sin(a), p[1], p[0] * math.sin(a) + p[2] * math.cos(a)))
        t += shift(lb, x, 0, z)
    return t


def _prop(asset_id, tris, mounts=None):
    node = Node(asset_id)
    node.add("opaque", tris)
    for name, p in (mounts or {}).items():
        node.child(name, p)
    return node


FILES = {
    "props/bones.glb": (lambda: _prop("prop.bones", bones()), 800),
}


def main():
    for rel, (build, budget) in FILES.items():
        n = write_glb(out_path(*rel.split("/")), build(), MATERIALS)
        print(f"{rel}: {n} tris (budget {budget})")
        if n > budget:
            raise SystemExit(f"{rel}: {n} tris breaks the {budget}-tri budget")


if __name__ == "__main__":
    main()
