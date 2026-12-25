"""Ammunition, medicine, the ore scanner, the weapon mods, the charm and the things one throws or drinks, in the neutral look
(docs/visual/ITEM_SET.md): built, painted and baked, no source file.

art/tools/items.sh supplies items mod.coil ...

Metres, +Y up, the broad side to -X, where the icon's camera stands. Base at the
origin; what is thrown or drunk is centred on its middle, where its `grip` is.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parts  # noqa: E402
from crafted import ball, bolt, curve, flat, glass, hoop, loft, place, rest, stuff, sweep, wire  # noqa: E402
from parts import box, build, cut, lathe, rod, screw, slab, tube  # noqa: E402

parts.PAINTS.update({
    "cork": ((0.36, 0.21, 0.105), (0.46, 0.30, 0.17), 0.0, 0.85, 0.80, 420, 0.6),
    "cloth": ((0.50, 0.46, 0.38), (0.62, 0.58, 0.50), 0.0, 0.92, 0.85, 1100, 0.6),
    "char": ((0.022, 0.018, 0.016), (0.09, 0.06, 0.045), 0.0, 0.95, 0.90, 700, 0.6),
    "pad": ((0.42, 0.17, 0.15), (0.50, 0.24, 0.21), 0.0, 0.65, 0.60, 900, 0.3),
    "claw": ((0.12, 0.085, 0.06), (0.30, 0.24, 0.18), 0.0, 0.40, 0.35, 700, 0.1),
    "hot": ((0.30, 0.075, 0.12), (0.62, 0.28, 0.16), 1.0, 0.32, 0.24, 900, 0.03),
})
VIEWS = {"consumable.stim": "24 22", "mod.barrel": "52 48", "mod.coil": "38 26", "charm.rabbit": "20 14"}


# ---- ammunition: the cells the guns' magazines show, three in a clip ---------------

def clip(nose, height, bands=0, back="graphite"):
    """Three cells in a graphite clip with an orange pull; `nose(y)` makes the end of one that stands on height y; `bands` rings lie over the charge."""
    t, pitch, r = [], 0.0225, 0.0092
    for k in (-1, 0, 1):
        z = k * pitch
        cell = [lathe("steel", [(0.0010, 0), (0.0010, r - 0.0008), (0.0024, r), (0.0060, r), (0.0070, r - 0.0014), (0.0092, r - 0.0014), (0.0100, r), (0.0190, r), (0.0190, 0)], axis="y", sides=20, closed=False),
                lathe("cyan", [(0.0180, 0), (0.0180, r - 0.0016), (height - 0.0030, r - 0.0016), (height - 0.0030, 0)], axis="y", sides=16, closed=False),
                lathe("graphite", [(height - 0.0060, r - 0.0020), (height - 0.0060, r), (height, r), (height, r - 0.0020)], axis="y", sides=20)]
        for i in range(bands):
            y = 0.0190 + (height - 0.0250) * (i + 1) / (bands + 1)
            cell.append(lathe("graphite", [(y - 0.0012, r - 0.0020), (y - 0.0012, r - 0.0004), (y + 0.0012, r - 0.0004), (y + 0.0012, r - 0.0020)], axis="y", sides=18))
        for a in (0.9, 0.9 + 2 * math.pi / 3, 0.9 + 4 * math.pi / 3):       # the cage over the charge
            cell.append(box("graphite", (0.0030, height - 0.0230, 0.0040), ((r - 0.0011) * math.cos(a), (height + 0.0130) / 2, (r - 0.0011) * math.sin(a)), 0.0006, turn=(0, -math.degrees(a), 0)))
        t += place(cell + nose(height), (0, 0, z))
    long_ = pitch * 3 + 0.0030
    rail = box(back, (0.0240, 0.0110, long_), (0.0, 0.0085, 0), 0.0022)
    cut([rail], [rod("dark", 0.0055, 0.03, r + 0.0004, (0, 0, k * pitch), "y", sides=20) for k in (-1, 0, 1)])
    t.append(rail)
    for z in (-pitch / 2, pitch / 2):
        t += bolt((-0.0118, 0.0085, z), "x", -1, 0.0021)
    plate = box("graphite", (0.0040, 0.0200, long_ - 0.0040), (0.0115, 0.0180, 0), 0.0012)
    cut([plate], [box("dark", (0.0020, 0.0030, 0.0130), (0.0135, 0.0230 - 0.0050 * i, k * pitch), 0) for k in (-1, 0, 1) for i in range(2)])
    t += [plate,
          box("orange", (0.0130, 0.0100, 0.0090), (0.0010, 0.0085, -long_ / 2 - 0.0030), 0.0020), box("dark", (0.0008, 0.0060, 0.0014), (-0.0058, 0.0085, -long_ / 2 - 0.0040), 0)]
    return t


def cells():
    """Energy cells: three cyan charge cells, two rings round each, with flat contact caps, standing in a graphite clip with an orange pull; 7 cm wide, 6 cm high."""
    def nose(y):
        return [lathe("steel", [(y - 0.0010, 0.0080), (y + 0.0020, 0.0080), (y + 0.0034, 0.0066), (y + 0.0034, 0.0044), (y + 0.0066, 0.0040), (y + 0.0074, 0.0030), (y + 0.0074, 0)], axis="y", sides=20, closed=False)]
    return rest(clip(nose, 0.0480, 2)), {}


def cells_ap():
    """AP cells: the same three cells with long hardened steel points and a black collar, in the clip; 7 cm wide, 8 cm high."""
    def nose(y):
        return [lathe("bright", [(y - 0.0010, 0.0066), (y + 0.0040, 0.0066), (y + 0.0125, 0.0050), (y + 0.0250, 0.0022), (y + 0.0315, 0.0004), (y + 0.0318, 0)], axis="y", sides=20, closed=False),
                lathe("graphite", [(y - 0.0010, 0.0060), (y - 0.0010, 0.0094), (y + 0.0010, 0.0102), (y + 0.0036, 0.0102), (y + 0.0050, 0.0088), (y + 0.0050, 0.0060)], axis="y", sides=20)]
    return rest(clip(nose, 0.0440, 1, "steel")), {}


def cells_hp():
    """Hollow cells: the same three cells, short, each with an open flared copper mouth, in the clip; 7 cm wide, 5 cm high."""
    def nose(y):
        mouth = lathe("copper", [(y - 0.0040, 0.0040), (y - 0.0010, 0.0082), (y + 0.0030, 0.0088), (y + 0.0085, 0.0108), (y + 0.0098, 0.0104), (y + 0.0098, 0.0088), (y + 0.0030, 0.0058), (y - 0.0010, 0.0030)], axis="y", sides=20)
        cut([mouth], [box("dark", (0.0300, 0.0085, 0.0022), (0, y + 0.0090, 0), 0, turn=(0, 30 + 60 * k, 0)) for k in range(3)])
        return [mouth, rod("cyan", y - 0.0040, y - 0.0004, 0.0052, (0, 0, 0), "y", 0.0004, 12)]
    return rest(clip(nose, 0.0350)), {}


# ---- medicine -----------------------------------------------------------------------

def fat(objs, k):
    """Make a long thing thicker, not longer."""
    for o in objs:
        for v in o.data.vertices:
            v.co.x, v.co.z = v.co.x * k, v.co.z * k


def medkit():
    """Medkit: a white hard case with black corners, a raised orange cross, two latches and a folding handle, a card pocket behind; 20 cm wide."""
    w, h, d = 0.190, 0.115, 0.070        # z, y, x
    side = lambda k, c: [(-w / 2 + k + c, k), (w / 2 - k - c, k), (w / 2 - k, k + c), (w / 2 - k, h - k - c), (w / 2 - k - c, h - k), (-w / 2 + k + c, h - k), (-w / 2 + k, h - k - c), (-w / 2 + k, k + c)]
    t = [slab("enamel", side(0.0, 0.016), d / 2 - 0.0015, x=-d / 4 - 0.0008, bevel=0.0050, segments=2), slab("enamel", side(0.0, 0.016), d / 2 - 0.0015, x=d / 4 + 0.0008, bevel=0.0050, segments=2),
         slab("rubber", side(0.0020, 0.015), 0.0080, bevel=0.0005)]
    for sz in (-1, 1):                      # bumpers over the corners
        for top in (0, 1):
            pts = [(0.099, 0.030), (0.099, 0.0145), (0.0825, -0.0030), (0.062, -0.0030), (0.062, 0.0030), (0.079, 0.0030), (0.0925, 0.0170), (0.0925, 0.030)]
            t.append(slab("rubber", [(sz * z, h - y if top else y) for z, y in pts], d + 0.0050, bevel=0.0020, segments=1))
    face = -d / 2
    frame = slab("graphite", [(-0.036, 0.022), (0.036, 0.022), (0.043, 0.029), (0.043, 0.087), (0.036, 0.094), (-0.036, 0.094), (-0.043, 0.087), (-0.043, 0.029)], 0.0030, x=face - 0.0004, bevel=0.0010)
    inner = slab("enamel", [(-0.034, 0.0250), (0.034, 0.0250), (0.040, 0.0310), (0.040, 0.0850), (0.034, 0.0910), (-0.034, 0.0910), (-0.040, 0.0850), (-0.040, 0.0310)], 0.0022, x=face - 0.0012, bevel=0.0006)
    a, c, m = 0.0095, 0.0275, 0.058
    cross = slab("orange", [(-a, m - c), (a, m - c), (a, m - a), (c, m - a), (c, m + a), (a, m + a), (a, m + c), (-a, m + c), (-a, m + a), (-c, m + a), (-c, m - a), (-a, m - a)], 0.0060, x=face - 0.0030, bevel=0.0014)
    t += [frame, inner, cross]
    for z in (-0.0620, 0.0620):             # ribs beside it, latches over the seam
        t += [box("graphite", (0.0026, 0.0040, 0.0180), (face - 0.0006, 0.044 + k * 0.0100, z), 0.0008) for k in range(4)]
        t += [box("steel", (0.0300, 0.0036, 0.0190), (0, h + 0.0014, z), 0.0010), box("graphite", (0.0190, 0.0050, 0.0130), (-0.0030, h + 0.0040, z), 0.0014), rod("steel", z - 0.0085, z + 0.0085, 0.0026, (0.0120, h + 0.0036, 0), "z", 0.0004, 10)]
    for s in (-1, 1):                       # the handle, laid back
        t += [box("graphite", (0.0150, 0.0120, 0.0100), (0.0, h + 0.0050, s * 0.0440), 0.0024)] + bolt((0, h + 0.0060, s * 0.0490), "z", s, 0.0028)
    grip = curve([(0, h + 0.0060, -0.0420), (-0.0020, h + 0.0200, -0.0400), (-0.0040, h + 0.0290, -0.0300), (-0.0040, h + 0.0300, 0.0), (-0.0040, h + 0.0290, 0.0300), (-0.0020, h + 0.0200, 0.0400), (0, h + 0.0060, 0.0420)], 3)
    t.append(wire("graphite", grip, 0.0044, 12))
    t.append(rod("rubber", -0.0270, 0.0270, 0.0076, (-0.0040, h + 0.0298, 0), "z", 0.0020, 16))
    back = d / 2                            # behind: a card pocket, two hinges, wall hooks
    t += [slab("graphite", [(-0.0480, 0.0270), (0.0480, 0.0270), (0.0480, 0.0720), (0.0420, 0.0780), (-0.0420, 0.0780), (-0.0480, 0.0720)], 0.0036, x=back, bevel=0.0010), box("enamel", (0.0012, 0.0420, 0.0800), (back + 0.0022, 0.0540, 0), 0.0004)]
    t += [box("dark", (0.0006, 0.0020, 0.0600 - 0.012 * (k % 3)), (back + 0.0029, 0.0660 - k * 0.0080, 0), 0) for k in range(4)]
    for z in (-0.0640, 0.0640):
        t += [box("steel", (0.0044, 0.0240, 0.0110), (back, 0.0860, z), 0.0012)] + bolt((back + 0.0020, 0.0920, z), "x", 1, 0.0022) + bolt((back + 0.0020, 0.0800, z), "x", 1, 0.0022)
    return rest(t), {}


def stim():
    """Combat stim: a spring-loaded injector lying on its clip. Glass barrel of amber serum, the cocked spring round its plunger, an orange thumb button, a short needle; 19 cm long."""
    serum = stuff("serum", [(0.0, (0.20, 0.050, 0.001)), (0.5, (0.42, 0.145, 0.002)), (1.0, (0.62, 0.30, 0.010))], scale=90, rough=0.15, dirt=False, glow=True)
    glass((0.85, 0.95, 1.0), 0.10, 0.04)
    y, r = 0.0225, 0.0165
    t = [rod(serum, -0.0420, 0.0060, r - 0.0030, (0, y, 0), "z", 0.0006, 24), lathe("lens", [(-0.0440, r - 0.0014), (0.0240, r - 0.0014)], at=(0, y, 0), sides=28, closed=False),
         rod("rubber", 0.0060, 0.0110, r - 0.0026, (0, y, 0), "z", 0.0010, 24), rod("steel", 0.0110, 0.0800, 0.0042, (0, y, 0), "z", 0.0006, 14),
         lathe("graphite", [(-0.0400, r - 0.0030), (-0.0400, r + 0.0022), (-0.0412, r + 0.0034), (-0.0500, r + 0.0034), (-0.0530, r + 0.0010), (-0.0610, 0.0105), (-0.0625, 0.0088), (-0.0625, 0)], at=(0, y, 0), sides=28, closed=False),
         lathe("enamel", [(-0.0445, r + 0.0030), (-0.0445, r + 0.0044), (-0.0482, r + 0.0044), (-0.0482, r + 0.0030)], at=(0, y, 0), sides=28),
         lathe("steel", [(-0.0620, 0.0064), (-0.0690, 0.0056), (-0.0705, 0.0040), (-0.0705, 0)], at=(0, y, 0), sides=16, closed=False),
         lathe("bright", [(-0.0700, 0.0015), (-0.0920, 0.0013), (-0.0975, 0.0002), (-0.0976, 0)], at=(0, y, 0), sides=10, closed=False),
         lathe("graphite", [(0.0220, r - 0.0030), (0.0220, r + 0.0022), (0.0232, r + 0.0034), (0.0310, r + 0.0034), (0.0322, r + 0.0022), (0.0322, 0.0050), (0.0310, 0.0044)], at=(0, y, 0), sides=28)]
    # finger wings and rails that join the two collars
    for k in range(3):
        a = math.pi / 2 + k * 2 * math.pi / 3
        t += place([box("enamel", (0.0070, 0.0030, 0.0700), (0, r + 0.0006, -0.0090), 0.0010)] + ([box("graphite", (0.0034, 0.0014, 0.0480), (0, r + 0.0024, -0.0090), 0.0004)]), (0, y, 0), (0, 0, math.degrees(a) - 90 + 60))
    for s in (-1, 1):
        t.append(box("graphite", (0.0150, 0.0085, 0.0070), (s * 0.0240, y, 0.0270), 0.0026))
    coil = [(0.0098 * math.cos(a), y + 0.0098 * math.sin(a), 0.0330 + a / (2 * math.pi) * 0.0062) for a in (2 * math.pi * k / 14 for k in range(14 * 6 + 1))]
    t.append(wire("bright", coil, 0.0015, 6))
    t += [rod("graphite", 0.0705, 0.0745, 0.0135, (0, y, 0), "z", 0.0010, 24), rod("orange", 0.0740, 0.0860, 0.0150, (0, y, 0), "z", 0.0030, 28), rod("rubber", 0.0855, 0.0875, 0.0100, (0, y, 0), "z", 0.0008, 20)]
    # its clip
    t += [box("steel", (0.0100, 0.0022, 0.0800), (0, 0.0012, -0.0040), 0.0007)] + [box("steel", (0.0100, 0.0060, 0.0040), (0, 0.0030, z), 0.0008) for z in (-0.0440, 0.0270)]
    fat(t, 1.36)
    return rest(t), {}


# ---- the ore scanner ----------------------------------------------------------------

def scanner():
    """Ore scanner: a handheld detector. A round search coil over a white head with a lit screen, two knobs, a stub aerial, a rubber handle on a flat foot; stands 21 cm high."""
    t = []
    head = [(-0.0480, 0.0960), (-0.0400, 0.0860), (0.0400, 0.0860), (0.0480, 0.0960), (0.0480, 0.1540), (0.0380, 0.1660), (-0.0380, 0.1660), (-0.0480, 0.1540)]
    body = slab("enamel", head, 0.0300, bevel=0.0045, segments=2)
    back = slab("graphite", [(z * 0.93, 0.126 + (y - 0.126) * 0.93) for z, y in head], 0.0380, x=0.0040, bevel=0.0040, segments=2)
    x = -0.0150
    screen = [(-0.0360, 0.1140), (-0.0310, 0.1090), (0.0310, 0.1090), (0.0360, 0.1140), (0.0360, 0.1490), (0.0310, 0.1540), (-0.0310, 0.1540), (-0.0360, 0.1490)]
    bezel = slab("graphite", screen, 0.0060, x=x - 0.0012, bevel=0.0016)
    cut([bezel], [slab("dark", [(z * 0.90, 0.1315 + (y - 0.1315) * 0.86) for z, y in screen], 0.0060, x=x - 0.0050, bevel=0)])
    t += [body, back, bezel]
    f, my = x - 0.0022, 0.1315                                # a radar: rings, a cross, the sweep and what it found
    for q in (0.0070, 0.0165):
        t.append(sweep("cyan", [(f, my + q * math.sin(a), q * math.cos(a)) for a in (2 * math.pi * k / 24 for k in range(24))], flat(0.0011, 0.0010, 0), up=(1, 0, 0), closed=True))
    t += [box("cyan", (0.0010, 0.0008, 0.0560), (f, my, 0), 0), box("cyan", (0.0010, 0.0340, 0.0008), (f, my, 0), 0)]
    t += [slab("cyan", [(0, my)] + [(0.0165 * math.cos(a), my + 0.0165 * math.sin(a)) for a in (math.radians(100 + 38 * k / 5) for k in range(6))], 0.0008, x=f, bevel=0)]
    t += [rod("orange", f + 0.0005, f - 0.0010, q, (0, y, z), "x", 0.0003, 14) for q, y, z in ((0.0042, 0.1385, 0.0190), (0.0026, 0.1235, -0.0110), (0.0022, 0.1220, 0.0100))]
    # buttons under the screen
    t += [box("rubber", (0.0040, 0.0060, 0.0120), (x - 0.0008, 0.0980, z), 0.0012) for z in (-0.0240, -0.0080, 0.0080)]
    t += [lathe("steel", [(x + 0.0010, 0.0066), (x - 0.0050, 0.0060), (x - 0.0060, 0.0050), (x - 0.0060, 0)], at=(0, 0.0980, 0.0260), axis="x", sides=16, closed=False), box("dark", (0.0010, 0.0050, 0.0012), (x - 0.0060, 0.1000, 0.0260), 0)]
    # the search coil
    cy = 0.1995
    t += [hoop("graphite", 0.0300, 0, (0, cy, 0), "x", 36, section=flat(0.0110, 0.0150, 0.0030)), hoop("copper", 0.0300, 0, (0, cy, 0), "x", 36, section=flat(0.0126, 0.0064, 0.0010))]
    for k in range(3):
        a = math.pi / 2 + k * 2 * math.pi / 3 + math.pi / 3
        t += place([box("enamel", (0.0190, 0.0150, 0.0110), (0, 0.0300, 0), 0.0022)] + screw((-0.0095, 0.0300, 0), -1, 0.0020), (0, cy, 0), (math.degrees(a), 0, 0))
    t += [box("graphite", (0.0160, 0.0120, 0.0300), (0, 0.1690, 0), 0.0026)]
    # aerial and dial on the shoulder
    t += [rod("graphite", 0.1600, 0.1740, 0.0056, (0.0040, 0, 0.0400), "y", 0.0010, 14), rod("rubber", 0.1730, 0.2060, 0.0036, (0.0040, 0, 0.0400), "y", 0.0012, 12), rod("orange", 0.2050, 0.2110, 0.0044, (0.0040, 0, 0.0400), "y", 0.0012, 14)]
    t += [rod("steel", -0.0470, -0.0545, 0.0100, (0.0020, 0.1300, 0), "z", 0.0010, 10), rod("graphite", -0.0530, -0.0570, 0.0075, (0.0020, 0.1300, 0), "z", 0.0008, 14)]
    # handle and foot
    grip = slab("rubber", [(-0.0190, 0.0880), (-0.0175, 0.0640), (-0.0200, 0.0320), (0.0200, 0.0320), (0.0185, 0.0640), (0.0210, 0.0880)], 0.0300, bevel=0.0075, segments=2)
    cut([grip], [box("dark", (0.08, 0.0026, 0.0260), (0, 0.0430 + k * 0.0085, 0), 0) for k in range(4)])
    t += [grip, box("graphite", (0.0340, 0.0090, 0.0460), (0, 0.0840, 0), 0.0020), box("graphite", (0.0420, 0.0110, 0.0520), (0, 0.0275, 0), 0.0030), box("graphite", (0.0100, 0.0180, 0.0060), (0, 0.0720, -0.0210), 0.0018)]
    hatch = [box("enamel", (0.0030, 0.0420, 0.0560), (0.0232, 0.1270, 0), 0.0010)]
    cut(hatch, [box("dark", (0.0040, 0.0030, 0.0340), (0.0252, 0.1160 + 0.0070 * k, 0), 0) for k in range(4)])
    t += hatch + [w for y, z in ((0.1100, -0.0240), (0.1440, 0.0240)) for w in bolt((0.0240, y, z), "x", 1, 0.0020)]
    for z in (-0.0410, 0.0410):
        t += screw((x, 0.1600, z * 0.88), -1, 0.0022)
    return rest(t), {}


# ---- weapon mods ---------------------------------------------------------------------

def barrel():
    """Long barrel: a fluted steel barrel, threaded at the back, in a slotted white heat shroud, an orange nut and a crowned muzzle; lies flat, 22 cm long."""
    y = 0.0220
    core = lathe("steel", [(0.1300, 0.0062), (0.1300, 0.0095), (0.1285, 0.0105), (-0.1500, 0.0105), (-0.1500, 0.0062)], at=(0, y, 0), sides=24)
    cut([core], [place([box("graphite", (0.0044, 0.0060, 0.0560), (0, 0.0118, -0.1050), 0.0014)], (0, y, 0), (0, 0, 60 * k + 30))[0] for k in range(6)])
    shroud = tube("enamel", 0.0620, -0.0640, 0.0190, 0.0155, y, 0.0014, sides=30)
    slots = []
    for k in range(6):
        for n in range(3):
            z = 0.0420 - n * 0.0400
            slots += place([slab("graphite", [(z - 0.0150, -0.0008), (z - 0.0118, 0.0040), (z + 0.0150, 0.0040), (z + 0.0150, 0.0008), (z + 0.0118, -0.0040), (z - 0.0150, -0.0040)], 0.0200, x=0.0190, bevel=0)], (0, y, 0), (0, 0, 60 * k))
    cut([shroud], slots)
    t = [core, shroud, tube("dark", 0.0600, -0.0620, 0.0112, 0.0100, y, 0.0002, sides=20)]
    thread = [q for k in range(7) for q in ((0.1010 + k * 0.0036, 0.0106), (0.1028 + k * 0.0036, 0.0122))]
    t.append(lathe("steel", [(0.0990, 0.0100)] + thread + [(0.1270, 0.0100)], at=(0, y, 0), sides=20))
    nut = rod("orange", 0.0620, 0.0780, 0.0220, (0, y, 0), "z", 0.0022, 8)
    t += [nut, tube("graphite", 0.0770, 0.0900, 0.0165, 0.0100, y, 0.0016, sides=24), tube("graphite", -0.0630, -0.0730, 0.0205, 0.0100, y, 0.0018, sides=30)]
    crown = lathe("graphite", [(-0.1380, 0.0100), (-0.1380, 0.0140), (-0.1395, 0.0155), (-0.1570, 0.0155), (-0.1590, 0.0140), (-0.1590, 0.0092), (-0.1540, 0.0066), (-0.1500, 0.0062)], at=(0, y, 0), sides=26)
    cut([crown], [place([box("dark", (0.0050, 0.0100, 0.0100), (0, 0.0160, -0.1490), 0)], (0, y, 0), (0, 0, 60 * k))[0] for k in range(6)])
    t += [crown, rod("dark", -0.1400, -0.1390, 0.0064, (0, y, 0), "z"), rod("dark", 0.1200, 0.1190, 0.0064, (0, y, 0), "z")]
    fat(t, 1.55)
    for o in t:                          # a stub of a barrel: the icon has to show its slots
        for v in o.data.vertices:
            v.co.y *= 0.76
    return rest(t), {}


def magazine():
    """Extended magazine: a long curved box, white sides, eleven lit cells down its front edge, one cell in the open lips, an orange band above a rubber foot; stands 21 cm high."""
    rings = lambda w, z0, z1, a, c, n=9: [[(sx * w, *bend(a + (c - a) * i / n, z)) for sx, z in ((-1, z0), (1, z0), (1, z1), (-1, z1))] for i in range(n + 1)]

    def bend(s, z):
        """(y, z) at s up the magazine (0 = foot, 1 = lips), z across it: an arc of 0.42 m, leaning on its foot."""
        big, a = 0.42, s * 0.200 / 0.42
        return (big - z) * math.sin(a), big - (big - z) * math.cos(a)
    t = [loft("graphite", rings(0.0140, -0.0290, 0.0290, 0.04, 0.93), bevel=0.0024)]
    for sx in (-1, 1):
        shell = loft("enamel", [[(sx * x, y, z) for x, y, z in ring] for ring in ([(0.0130, *bend(s, -0.0105)), (0.0162, *bend(s, -0.0105)), (0.0162, *bend(s, 0.0265)), (0.0130, *bend(s, 0.0265))] for s in (0.13 + 0.72 * i / 9 for i in range(10)))], bevel=0.0011)
        t.append(shell)
        t.append(loft("dark", [[(sx * x, y, z) for x, y, z in ring] for ring in ([(0.0130, *bend(s, -0.0250)), (0.0146, *bend(s, -0.0250)), (0.0146, *bend(s, -0.0135)), (0.0130, *bend(s, -0.0135))] for s in (0.13 + 0.72 * i / 9 for i in range(10)))]))
        for k in range(11):
            s0, s1 = 0.145 + k * 0.0635, 0.145 + k * 0.0635 + 0.0440
            t.append(loft("cyan", [[(sx * x, *bend(s, z)) for x, z in ((0.0136, -0.0236), (0.0156, -0.0236), (0.0156, -0.0150), (0.0136, -0.0150))] for s in (s0, s1)], bevel=0.0004))
        for s in (0.24, 0.46, 0.68):       # pressed ribs, and screws
            t.append(loft("graphite", [[(sx * x, *bend(q, z)) for x, z in ((0.0150, -0.0040), (0.0170, -0.0040), (0.0170, 0.0200), (0.0150, 0.0200))] for q in (s, s + 0.035)], bevel=0.0006))
        for s in (0.17, 0.81):
            y, z = bend(s, 0.0190)
            t += screw((sx * 0.0162, y, z), sx, 0.0022)
    # foot, band, lips and the first cell
    t += [loft("rubber", [[(sx * (0.0195 - k), *bend(s, z)) for sx, z in ((-1, -0.0350 + k), (1, -0.0350 + k), (1, 0.0350 - k), (-1, 0.0350 - k))] for s, k in ((0.0, 0.0030), (0.012, 0), (0.055, 0), (0.068, 0.0025))]),
          loft("orange", rings(0.0168, -0.0318, 0.0318, 0.062, 0.102, 1), bevel=0.0010),
          loft("graphite", rings(0.0160, -0.0300, 0.0310, 0.885, 0.925, 1), bevel=0.0012)]
    y, z = bend(0.93, 0)
    top = [slab("steel", [(-0.0270, -0.0040), (0.0280, -0.0040), (0.0280, 0.0140), (0.0100, 0.0140), (-0.0020, 0.0060), (-0.0270, 0.0040)], 0.0030, x=sx * 0.0120, bevel=0.0007) for sx in (-1, 1)]
    top += [rod("cyan", -0.0180, 0.0200, 0.0082, (0, 0.0052, 0), "z", 0.0008, 16), rod("steel", -0.0250, -0.0170, 0.0090, (0, 0.0052, 0), "z", 0.0016, 16), rod("steel", 0.0190, 0.0260, 0.0090, (0, 0.0052, 0), "z", 0.0010, 16)]
    t += place(top, (0, y, z), (math.degrees(0.93 * 0.200 / 0.42), 0, 0))
    return rest(t), {}


def coil():
    """Overcharged coil: heavy copper turns, blued by heat, round a glowing core between two black end plates, an orange clamp, two capacitors and a cable; 15 cm long."""
    y, t = 0.0400, []
    t += [rod("cyan", -0.0520, 0.0520, 0.0135, (0, y, 0), "z", 0.0010, 20)]
    seg, big, turns = 14, 0.0225, 6
    path = [(big * math.cos(a), y + big * math.sin(a), -0.0400 + a / (2 * math.pi) * 0.0133) for a in (2 * math.pi * k / seg for k in range(turns * seg + 1))]
    heat = [int(1.9 * seg), int(4.1 * seg)]
    t += [wire("copper", path[:heat[0] + 1], 0.0043, 11), wire("hot", path[heat[0] - 1:heat[1] + 2], 0.0045, 11), wire("copper", path[heat[1]:], 0.0043, 11)]
    for s in (-1, 1):
        plate = slab("graphite", [(-0.0330, y - 0.0230), (-0.0230, y - 0.0330), (0.0230, y - 0.0330), (0.0330, y - 0.0230), (0.0330, y + 0.0230), (0.0230, y + 0.0330), (-0.0230, y + 0.0330), (-0.0330, y + 0.0230)], 0.0110, bevel=0.0024, segments=1)
        place([plate], turn=(0, 90, 0))
        place([plate], (0, 0, s * 0.0530))
        cut([plate], [rod("dark", -0.09, 0.09, 0.0105, (0, y, 0), "z", sides=20)])
        t += [plate, lathe("steel", [(s * 0.0575, 0.0100), (s * 0.0575, 0.0170), (s * 0.0605, 0.0170), (s * 0.0620, 0.0155), (s * 0.0620, 0.0118), (s * 0.0600, 0.0100)], at=(0, y, 0), sides=24)]
        t.append(rod("cyan", s * 0.0500, s * 0.0590, 0.0104, (0, y, 0), "z", 0.0004, 16))
        for a in range(4):
            q = math.pi / 4 + a * math.pi / 2
            t += bolt((0.0330 * math.cos(q), y + 0.0330 * math.sin(q), s * 0.0585), "z", s, 0.0031)
    for q in (0, 1, 2, 3):                   # tie rods between the plates
        a = math.pi / 4 + q * math.pi / 2
        t.append(rod("steel", -0.0500, 0.0500, 0.0026, (0.0330 * math.cos(a), y + 0.0330 * math.sin(a), 0), "z", 0.0003, 8))
    # the mount under it, an orange clamp over it
    t += [box("enamel", (0.0480, 0.0090, 0.0980), (0, 0.0045, 0), 0.0022), box("graphite", (0.0240, 0.0090, 0.0700), (0, -0.0010, 0), 0.0016)]
    clamp = [(-(0.0305) * math.cos(a), y + 0.0305 * math.sin(a), 0.0300) for a in (math.radians(-38 + 256 * k / 14) for k in range(15))]
    t += [sweep("orange", [clamp[0][:1] + (0.0070, 0.0300)] + clamp + [clamp[-1][:1] + (0.0070, 0.0300)], flat(0.0030, 0.0100, 0.0006), up=(0, 0, 1))]
    t += [box("steel", (0.0120, 0.0060, 0.0120), (0, y + 0.0330, 0.0300), 0.0012)] + bolt((0, y + 0.0355, 0.0300), "y", 1, 0.0031)
    # the lead: from the first turn into the mount
    t += [wire("rubber", curve([(0.0225, y, -0.0400), (0.0300, y - 0.0060, -0.0420), (0.0320, y - 0.0220, -0.0400), (0.0220, 0.0060, -0.0380)], 4), 0.0040, 11)]
    return rest(t), {}


# ---- the charm -----------------------------------------------------------------------

def rabbit():
    """Rabbit's Foot: a grey rabbit's foot in a steel cap on a chain, with an orange tag that shows whose foot it was; hangs from a ring, 16 cm high."""
    fur = stuff("fur", [(0.0, (0.060, 0.042, 0.030)), (0.35, (0.155, 0.112, 0.078)), (0.68, (0.330, 0.260, 0.190)), (1.0, (0.66, 0.59, 0.50))], scale=420, rough=0.94, along=(0.120, 0.000), stretch=(1, 1, 0.10), mix=0.42,
                bump=(520, 0.55), tip=0.42, dirt=False)
    rnd = random.Random(7)
    # (y, half depth x, half width z): narrow at the cap, broad over the toes, seen on its sole
    rows = [(0.0900, 0.0105, 0.0118), (0.0800, 0.0135, 0.0150), (0.0660, 0.0142, 0.0162), (0.0520, 0.0138, 0.0176), (0.0400, 0.0136, 0.0200), (0.0290, 0.0130, 0.0215), (0.0200, 0.0112, 0.0205), (0.0140, 0.0080, 0.0165)]
    sides, rings = 14, []
    for y, rx, rz in rows:
        rings.append([(rx * w * math.cos(a), y, rz * w * math.sin(a)) for a in (2 * math.pi * k / sides for k in range(sides)) for w in (1 + 0.07 * noise.noise(Vector((math.cos(a) * 2, y * 60, math.sin(a) * 2))),)])
    t = [loft(fur, rings)]

    def egg(mat, at, size, sides=12, n=6):
        """A stretched ball."""
        return loft(mat, [[(at[0] + size[0] * math.sin(q) * math.cos(a), at[1] - size[1] * math.cos(q), at[2] + size[2] * math.sin(q) * math.sin(a)) for a in (2 * math.pi * k / sides for k in range(sides))] for q in (math.pi * (0.04 + 0.92 * i / n) for i in range(n + 1))])
    for k in (-1.5, -0.5, 0.5, 1.5):         # four toes with claws and pads, the middle ones longer
        low = 0.0125 + abs(k) * 0.0024
        t += [egg(fur, (-0.0010, low, k * 0.0104), (0.0098, 0.0128, 0.0060)), egg("pad", (-0.0088, low + 0.0010, k * 0.0104), (0.0030, 0.0056, 0.0036), 10, 4)]
        t.append(wire("claw", [(-0.0010, low - 0.0100, k * 0.0106), (-0.0012, low - 0.0150, k * 0.0112), (-0.0034, low - 0.0185, k * 0.0114)], 0.0017, 7, scale=lambda f: 1.1 - 0.9 * f))
    t.append(egg("pad", (-0.0118, 0.0350, 0), (0.0040, 0.0080, 0.0120), 14, 5))

    def lock(y, a, long_, w, lift, sway):
        """One clump: broad at the root, its tip standing off the leg, darker at the root than at the tip."""
        def skin(q):
            """The leg's half widths at height q."""
            for (y0, x0, z0), (y1, x1, z1) in zip(rows, rows[1:]):
                if q >= y1:
                    f = min(1.0, max(0.0, (y0 - q) / (y0 - y1)))
                    return x0 + (x1 - x0) * f, z0 + (z1 - z0) * f
            return rows[-1][1:]
        rings = []
        ridge = rnd.uniform(-0.5, 0.5)
        for f, wide, up in ((0.0, 0.90, -0.0010), (0.42, 1.0, 0.40 * lift), (0.72, 0.62, 0.80 * lift), (1.0, 0.05, lift)):
            q, turn = y - long_ * f, a + sway * f * f
            rx, rz = skin(q)
            out, side = Vector((math.cos(turn), 0, math.sin(turn))), Vector((-math.sin(turn), 0, math.cos(turn)))
            c = Vector((rx * out.x, q, rz * out.z)) + out * up
            rings.append([c + side * w * wide - out * 0.0012 * wide, c + side * w * wide * ridge + out * 0.0018 * wide, c - side * w * wide - out * 0.0012 * wide])
        o = loft(fur, rings)
        o.data.attributes.new("tip", "FLOAT", "POINT").data.foreach_set("value", [f for f in (0.0, 0.25, 0.60, 1.0) for _ in range(3)])
        return o
    for n, (y, count, long_) in enumerate(((0.0230, 11, 0.013), (0.0350, 13, 0.019), (0.0460, 13, 0.023), (0.0570, 13, 0.026), (0.0680, 13, 0.027), (0.0780, 14, 0.027), (0.0855, 15, 0.024))):
        for k in range(count):           # long and thin, row over row, no two alike
            a = 2 * math.pi * (k + 0.5 * (n % 2) + rnd.uniform(-0.3, 0.3)) / count
            size = rnd.uniform(0.75, 1.2)
            if y < 0.058 and math.cos(a) < (-0.60 if y > 0.03 else -0.10):       # the pads and the toes' soles stay bare
                continue
            t.append(lock(y + rnd.uniform(-0.0035, 0.0035), a, long_ * size, 0.0043 * (0.6 + 0.4 * size) * rnd.uniform(0.8, 1.15), rnd.uniform(0.0008, 0.0052), rnd.uniform(-0.38, 0.38)))
    # cap, ring, chain
    t += [lathe("steel", [(0.0800, 0.0148), (0.0800, 0.0166), (0.0815, 0.0174), (0.0840, 0.0174), (0.0850, 0.0162), (0.0930, 0.0150), (0.0990, 0.0110), (0.1020, 0.0050), (0.1020, 0)], axis="y", sides=24, closed=False),
          lathe("graphite", [(0.0862, 0.0150), (0.0862, 0.0168), (0.0892, 0.0166), (0.0892, 0.0145)], axis="y", sides=24)]
    t.append(hoop("steel", 0.0046, 0.0012, (0, 0.1050, 0), "z", 14, 6))

    def link(at, turn):
        oval = [(0, 0.0062 * math.sin(a) + 0.0020 * (1 if math.sin(a) > 0 else -1), 0.0038 * math.cos(a)) for a in (2 * math.pi * (k + 0.5) / 12 for k in range(12))]
        return place([sweep("steel", oval, ball(0.0013, 6), up=(1, 0, 0), closed=True)], at, (0, turn, 0))
    for k in range(2):
        t += link((0, 0.1145 + k * 0.0125, 0), 0 if k % 2 == 0 else 90)
    t.append(hoop("steel", 0.0110, 0.0016, (0, 0.1450, 0), "x", 22, 8))
    # the tag: a rabbit's face, eyes crossed out
    ears = [(-0.0040, 0.0075), (-0.0048, 0.0190), (-0.0066, 0.0232), (-0.0094, 0.0222), (-0.0102, 0.0180), (-0.0088, 0.0066)]
    face = [(0.0118 * math.cos(a), 0.0100 * math.sin(a) - 0.0010) for a in (math.radians(145 + 250 * k / 14) for k in range(15))]
    outline = [(z, y) for z, y in face] + [(-z, y) for z, y in ears[::-1]] + ears
    tag = slab("orange", outline, 0.0030, bevel=0.0006)
    marks = []
    for z in (-0.0046, 0.0046):
        for turn in (45, -45):
            marks.append(place([box("dark", (0.0006, 0.0056, 0.0012), (-0.0016, 0, 0), 0)], (0, 0.0012, z), (turn, 0, 0))[0])
    marks += [box("dark", (0.0006, 0.0010, 0.0064), (-0.0016, -0.0062, 0), 0), box("bright", (0.0010, 0.0030, 0.0030), (-0.0017, -0.0082, 0), 0.0003)]
    tag = place([tag] + marks, turn=(-14, 0, 0))
    for o in tag:
        for v in o.data.vertices:
            v.co *= 1.35
    t += place(tag, (-0.0185, 0.0790, 0.0270), (0, 20, 0)) + [wire("steel", curve([(-0.0020, 0.1150, 0.0010), (-0.0090, 0.1165, 0.0100), (-0.0165, 0.1090, 0.0210), (-0.0188, 0.0880, 0.0268)], 4), 0.0008, 6)]
    return rest(t), {}


# ---- thrown and drunk: centred, `grip` in the middle -----------------------------------

GRIP = dict(grip=(0, 0, 0))


def frag():
    """Frag grenade: a white body cut in blocks, an orange band, a steel fuse with its lever and pull ring, a red lamp; upright, centred, 12 cm high."""
    prof = [(-0.0400, 0), (-0.0400, 0.0170), (-0.0360, 0.0235), (-0.0262, 0.0290)]
    for y0, r0, y1, r1 in ((-0.0262, 0.0290, -0.0226, 0.0304), (-0.0124, 0.0324, -0.0088, 0.0328), (0.0172, 0.0300, 0.0208, 0.0285)):     # cut rings between the blocks
        prof += [(y0, r0), (y0 + 0.0008, 0.0252), (y1 - 0.0008, 0.0252), (y1, r1)]
    prof += [(0.0310, 0.0215), (0.0340, 0.0150), (0.0340, 0)]
    prof = [p for k, p in enumerate(prof) if k == 0 or p != prof[k - 1]]
    body = lathe("enamel", prof, axis="y", sides=32, closed=False)
    cut([body], [place([box("graphite", (0.0200, 0.0560, 0.0036), (0.0362, -0.0030, 0), 0)], turn=(0, 45 * k + 20, 0))[0] for k in range(8)])
    t = [body, lathe("dark", [(-0.0360, 0), (-0.0350, 0.0200), (-0.0245, 0.0257), (0.0190, 0.0257), (0.0290, 0.0200), (0.0300, 0)], axis="y", sides=24, closed=False)]
    t += [lathe("orange", [(-0.0002, 0.0290), (-0.0002, 0.0334), (0.0012, 0.0344), (0.0072, 0.0342), (0.0086, 0.0330), (0.0086, 0.0290)], axis="y", sides=32),
          lathe("graphite", [(-0.0440, 0), (-0.0440, 0.0160), (-0.0428, 0.0175), (-0.0385, 0.0190), (-0.0385, 0)], axis="y", sides=28, closed=False),
          lathe("steel", [(0.0320, 0), (0.0320, 0.0185), (0.0335, 0.0195), (0.0375, 0.0195), (0.0390, 0.0180), (0.0390, 0.0135), (0.0520, 0.0120), (0.0520, 0)], axis="y", sides=24, closed=False),
          box("graphite", (0.0260, 0.0100, 0.0180), (0, 0.0555, 0), 0.0022), rod("red", 0.0600, 0.0635, 0.0046, (0.0040, 0, 0), "y", 0.0012, 14), rod("steel", 0.0595, 0.0618, 0.0064, (0.0040, 0, 0), "y", 0.0006, 14)]
    lever = curve([(0.0060, 0.0615, 0), (-0.0120, 0.0630, 0), (-0.0240, 0.0590, 0), (-0.0330, 0.0450, 0), (-0.0385, 0.0260, 0), (-0.0405, 0.0050, 0), (-0.0385, -0.0130, 0), (-0.0400, -0.0190, 0)], 3)[3:]
    t.append(sweep("steel", lever, flat(0.0135, 0.0024, 0.0005), up=[tuple(Vector((-(q.y - p.y), q.x - p.x, 0)).normalized()) for p, q in zip([lever[0]] + lever[:-1], lever[1:] + [lever[-1]])]))
    t += [rod("steel", -0.0160, 0.0140, 0.0018, (-0.0070, 0.0560, 0), "z", 0.0004, 8), hoop("bright", 0.0125, 0.0015, (-0.0070, 0.0470, -0.0165), "z", 24, 8)]
    return rest(t, centre=True), GRIP


def liquid(name, ramp, low, high, scale=70):
    return stuff(name, ramp, along=(low, high), scale=scale, rough=0.18, dirt=False, mix=0.5, glow=True)


def firebomb():
    """Firebomb flask: a glass bottle of burning-orange fuel in a black steel cage, a scorched rag stuffed in its neck; upright, centred, 20 cm high."""
    glass((0.90, 0.86, 0.72), 0.12, 0.05)
    fuel = liquid("fuel", [(0.0, (0.16, 0.006, 0.001)), (0.45, (0.42, 0.034, 0.002)), (0.80, (0.62, 0.110, 0.004)), (1.0, (0.70, 0.27, 0.020))], -0.095, 0.022)
    wall = [(-0.0960, 0.0300), (-0.0930, 0.0355), (-0.0860, 0.0380), (0.0050, 0.0380), (0.0200, 0.0350), (0.0330, 0.0230), (0.0400, 0.0165), (0.0600, 0.0150)]
    t = [lathe("lens", wall, axis="y", sides=32, closed=False), lathe(fuel, [(-0.0940, 0), (-0.0940, 0.0290), (-0.0915, 0.0335), (-0.0850, 0.0358), (0.0050, 0.0358), (0.0120, 0.0345), (0.0125, 0)], axis="y", sides=28, closed=False)]
    # cage: foot, two hoops, four straps up to the collar
    t += [lathe("graphite", [(-0.1000, 0), (-0.1000, 0.0350), (-0.0985, 0.0385), (-0.0850, 0.0408), (-0.0835, 0.0400), (-0.0835, 0.0375), (-0.0950, 0.0320), (-0.0950, 0)], axis="y", sides=32, closed=False),
          lathe("orange", [(-0.0400, 0.0382), (-0.0400, 0.0402), (-0.0390, 0.0410), (-0.0290, 0.0410), (-0.0280, 0.0402), (-0.0280, 0.0382)], axis="y", sides=32),
          lathe("graphite", [(0.0390, 0.0168), (0.0390, 0.0205), (0.0402, 0.0216), (0.0490, 0.0216), (0.0502, 0.0205), (0.0502, 0.0155)], axis="y", sides=24)]
    for k in range(4):
        strap = curve([(0.0395, -0.0900, 0), (0.0398, -0.0500, 0), (0.0398, 0.0040, 0), (0.0372, 0.0210, 0), (0.0255, 0.0350, 0), (0.0205, 0.0440, 0)], 3)
        up = [tuple(Vector((q.y - p.y, -(q.x - p.x), 0)).normalized()) for p, q in zip([strap[0]] + strap[:-1], strap[1:] + [strap[-1]])]
        t += place([sweep("graphite", strap, flat(0.0075, 0.0026, 0.0005), up=up)] + bolt((0.0400, -0.0340, 0), "x", 1, 0.0030) + bolt((0.0398, -0.0890, 0), "x", 1, 0.0024), turn=(0, 45 + 90 * k + 8, 0))
    # the rag: a wad in the neck, five torn tongues out of it, their ends burnt
    rnd = random.Random(3)
    t.append(lathe("cloth", [(0.0420, 0), (0.0420, 0.0120), (0.0560, 0.0135), (0.0640, 0.0125), (0.0690, 0.0070), (0.0690, 0)], axis="y", sides=12, closed=False))
    for turn, high, out, w in ((10, 0.029, 0.016, 0.026), (82, 0.021, 0.026, 0.024), (150, 0.034, 0.010, 0.025), (222, 0.012, 0.030, 0.026), (300, 0.024, 0.022, 0.023)):
        line = [(0.0070, 0.0560), (0.0105, 0.0660), (0.0110 + out * 0.35, 0.0660 + high * 0.55), (0.0110 + out * 0.75, 0.0660 + high * 0.98), (0.0110 + out, 0.0660 + high * (0.82 if high > 0.02 else -1.0))]
        line = curve([(x, y, 0) for x, y in line], 3)
        rings, n = [], len(line)
        for i, p in enumerate(line):
            d = (line[min(i + 1, n - 1)] - line[max(i - 1, 0)]).normalized()
            up, f = Vector((-d.y, d.x, 0)), i / (n - 1)
            half = w / 2 * (0.75 + 0.5 * f - 0.75 * f ** 5)
            fold = [(q, 0.0022 * math.sin(q * 7 + turn + f * 3) * (0.4 + f)) for q in (-1, -0.5, 0, 0.5, 1)]
            rings.append([p + Vector((0, 0, q * half)) + up * (h + 0.0008) for q, h in fold] + [p + Vector((0, 0, q * half)) + up * (h - 0.0008) for q, h in fold[::-1]])
        k = n - 4 if high > 0.02 else n - 2
        t += place([loft("cloth", rings[:k]), loft("char", rings[k - 1:])], turn=(0, turn, 0))
    t += [
          lathe("steel", [(0.0560, 0.0150), (0.0560, 0.0172), (0.0590, 0.0172), (0.0590, 0.0150)], axis="y", sides=20)]
    return rest(t, centre=True), GRIP


def acid():
    """Acid vial: a thin round flask of thick green acid with a long neck, held in three steel claws under a white screw cap; upright, centred, 18 cm high."""
    glass((0.72, 0.92, 0.78), 0.34, 0.04)   # dense enough to see the neck under the cap
    brew = liquid("brew", [(0.0, (0.004, 0.060, 0.004)), (0.40, (0.040, 0.21, 0.005)), (0.75, (0.150, 0.42, 0.008)), (1.0, (0.36, 0.60, 0.050))], -0.082, 0.012, 60)
    r, c = 0.0480, -0.0300
    arc = [(c - r * math.cos(a), r * math.sin(a)) for a in (math.radians(12 + 146 * k / 13) for k in range(14))]
    t = [lathe("lens", arc + [(0.0230, 0.0145), (0.0600, 0.0130)], axis="y", sides=36, closed=False)]
    r2, top = r - 0.0022, 0.0040
    inner = [(c - r2 * math.cos(a), r2 * math.sin(a)) for a in (math.radians(8 + 128 * k / 11) for k in range(12))]
    t.append(lathe(brew, [(c - r2, 0)] + inner + [(inner[-1][0] + 0.0004, 0)], axis="y", sides=30, closed=False))
    rnd = random.Random(2)
    for k in range(9):                    # bubbles at the surface
        a, q = rnd.uniform(0, 6.28), rnd.uniform(0.004, 0.026)
        s = rnd.uniform(0.0022, 0.0046)
        y0 = inner[-1][0]
        t.append(lathe(brew, [(y0 - 0.0002, s), (y0 + s * 0.6, s * 0.8), (y0 + s, 0)], at=(q * math.cos(a), 0, q * math.sin(a)), axis="y", sides=10, closed=False))
    t += [lathe("graphite", [(-0.0900, 0), (-0.0900, 0.0290), (-0.0885, 0.0305), (-0.0830, 0.0305), (-0.0810, 0.0280), (-0.0745, 0.0180), (-0.0790, 0.0)], axis="y", sides=30, closed=False),
          lathe("graphite", [(0.0230, 0.0142), (0.0230, 0.0190), (0.0245, 0.0202), (0.0310, 0.0202), (0.0325, 0.0190), (0.0325, 0.0135)], axis="y", sides=24)]
    for k in range(3):
        claw = curve([(0.0270, -0.0850, 0), (0.0440, -0.0680, 0), (0.0508, -0.0400, 0), (0.0492, -0.0140, 0), (0.0360, 0.0120, 0), (0.0200, 0.0280, 0)], 4)
        up = [tuple(Vector((q.y - p.y, -(q.x - p.x), 0)).normalized()) for p, q in zip([claw[0]] + claw[:-1], claw[1:] + [claw[-1]])]
        t += place([sweep("steel", claw, flat(0.0068, 0.0028, 0.0006), up=up)], turn=(0, 120 * k + 78, 0))
    cap = lathe("enamel", [(0.0560, 0.0125), (0.0560, 0.0190), (0.0575, 0.0205), (0.0730, 0.0205), (0.0750, 0.0185), (0.0750, 0)], axis="y", sides=30, closed=False)
    cut([cap], [box("graphite", (0.0050, 0.0140, 0.0032), (0.0212 * math.cos(a), 0.0650, 0.0212 * math.sin(a)), 0, turn=(0, -math.degrees(a), 0)) for a in (2 * math.pi * k / 12 for k in range(12))])
    t += [cap, lathe("orange", [(0.0515, 0.0125), (0.0515, 0.0165), (0.0525, 0.0175), (0.0558, 0.0175), (0.0568, 0.0165), (0.0568, 0.0125)], axis="y", sides=26),
          lathe("graphite", [(0.0740, 0), (0.0740, 0.0120), (0.0775, 0.0110), (0.0790, 0.0090), (0.0790, 0)], axis="y", sides=20, closed=False), hoop("steel", 0.0072, 0.0016, (0, 0.0845, 0), "x", 18, 7)]
    return rest(t, centre=True), GRIP


def draught():
    """Healing draught: a squat square-shouldered glass jar of berry-red draught, a wire-bailed cork, a leather neck cord and a white label with a cross; upright, centred, 14 cm high."""
    glass((0.92, 0.88, 0.86), 0.10, 0.05)
    berry = liquid("berry", [(0.0, (0.030, 0.0005, 0.003)), (0.45, (0.100, 0.0012, 0.009)), (0.80, (0.185, 0.003, 0.018)), (1.0, (0.32, 0.020, 0.042))], -0.066, 0.022, 65)

    def square(w, y, c):
        """An eight-cornered ring, a rounded square."""
        p = []
        for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            corner = [(sx * (w - c * (1 - math.cos(a))), sz * (w - c * (1 - math.sin(a)))) for a in (math.pi / 2 * k / 5 for k in range(6))]
            p += [(x, y, z) for x, z in (corner if sx * sz > 0 else corner[::-1])]
        return p
    skin = [square(0.0330, -0.0680, 0.012), square(0.0385, -0.0640, 0.014), square(0.0400, -0.0580, 0.015), square(0.0400, 0.0040, 0.015), square(0.0380, 0.0130, 0.016), square(0.0300, 0.0210, 0.018), square(0.0190, 0.0260, 0.0185), square(0.0165, 0.0300, 0.0163), square(0.0160, 0.0400, 0.0158)]
    jar = loft("lens", skin)
    bm = bmesh.new()                    # the glass is open at the ends
    bm.from_mesh(jar.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if len(f.verts) > 4], context="FACES")
    bm.to_mesh(jar.data)
    bm.free()
    t = [jar, loft(berry, [square(0.0310, -0.0660, 0.011), square(0.0362, -0.0625, 0.013), square(0.0378, -0.0575, 0.014), square(0.0378, 0.0030, 0.014), square(0.0368, 0.0085, 0.0145)])]
    t += [loft("graphite", [square(0.0350, -0.0720, 0.012), square(0.0395, -0.0700, 0.014), square(0.0415, -0.0660, 0.015), square(0.0415, -0.0590, 0.015), square(0.0390, -0.0585, 0.014)]),
          lathe("graphite", [(0.0330, 0.0150), (0.0330, 0.0195), (0.0342, 0.0206), (0.0400, 0.0206), (0.0412, 0.0195), (0.0412, 0.0140)], axis="y", sides=26),
          lathe("cork", [(0.0360, 0), (0.0360, 0.0140), (0.0420, 0.0152), (0.0540, 0.0168), (0.0560, 0.0155), (0.0560, 0)], axis="y", sides=24, closed=False),
          lathe("steel", [(0.0550, 0), (0.0550, 0.0110), (0.0575, 0.0110), (0.0590, 0.0090), (0.0590, 0)], axis="y", sides=20, closed=False)]
    for s in (-1, 1):                    # the bail
        t += [rod("steel", s * 0.0195, s * 0.0245, 0.0034, (0, 0.0370, 0), "z", 0.0008, 12)]
    t.append(wire("steel", curve([(0, 0.0370, -0.0230), (0, 0.0480, -0.0215), (0, 0.0600, -0.0130), (0, 0.0612, 0), (0, 0.0600, 0.0130), (0, 0.0480, 0.0215), (0, 0.0370, 0.0230)], 4), 0.0016, 8))
    # label on the side the icon shows, and the cord
    a, c = 0.0044, 0.0140
    for turn in (0, 180):
        lab = [box("enamel", (0.0016, 0.0400, 0.0460), (-0.0406, -0.0270, 0), 0.0006), slab("orange", [(a * u + c * v, -0.0270 + a * p + c * q) for u, v, p, q in ((-1, 0, 0, -1), (1, 0, 0, -1), (1, 0, -1, 0), (0, 1, -1, 0), (0, 1, 1, 0), (1, 0, 1, 0), (1, 0, 0, 1), (-1, 0, 0, 1), (-1, 0, 1, 0), (0, -1, 1, 0), (0, -1, -1, 0), (-1, 0, -1, 0))], 0.0020, x=-0.0414, bevel=0.0005)]
        t += place(lab, turn=(0, turn, 0))
    t += [hoop("leather", 0.0188, 0.0022, (0, 0.0296, 0), "y", 24, 8), hoop("leather", 0.0184, 0.0020, (0, 0.0262, 0), "y", 24, 8), wire("leather", curve([(-0.0180, 0.0290, -0.0070), (-0.0260, 0.0265, -0.0100), (-0.0350, 0.0160, -0.0130), (-0.0425, 0.0020, -0.0150), (-0.0430, -0.0100, -0.0160)], 4), 0.0018, 8),
          rod("leather", -0.0150, -0.0090, 0.0032, (-0.0430, 0, -0.0160), "y", 0.0008, 10)]
    return rest(t, centre=True), GRIP


ITEMS = {"ammo.cell": cells, "ammo.cell.ap": cells_ap, "ammo.cell.hp": cells_hp, "consumable.medkit": medkit, "consumable.stim": stim, "gadget.scanner": scanner,
         "mod.barrel": barrel, "mod.mag": magazine, "mod.coil": coil, "charm.rabbit": rabbit, "throw.frag": frag, "throw.fire": firebomb, "throw.acid": acid, "potion.heal": draught}

if __name__ == "__main__":
    build(ITEMS, __file__, 512, margin=0.009, views=VIEWS)
