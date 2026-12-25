"""The long guns in the neutral look (docs/visual/ITEM_SET.md): built from parts.py, painted and baked, no source file.

blender --factory-startup -b --python-exit-code 1 -P art/tools/bpy/guns.py -- OUT_DIR [weapon.id ...]

Contact points and mounts are tools/gun_holds.py's (WEAPONS, SOCKETS): the hands
were solved on its boxes, so the pistol grip, the fore-end and the receiver over
the grip stay inside them. A skin is the same gun in other paint.
"""
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import bake_item as bi  # noqa: E402
import gun_holds as hold  # noqa: E402
import parts  # noqa: E402
from parts import b, bake, box, cut, lathe, lens, rod, screw, slab, tube  # noqa: E402

BORE = 0.155
ATLAS = 2048
parts.PATCHY = True


def turned(points, at, degrees):
    """Side-view points about `at`, turned as gun_holds' tilt_x does (negative: the bottom goes back)."""
    a = math.radians(-degrees)
    return [(at[0] + z * math.cos(a) - y * math.sin(a), at[1] + z * math.sin(a) + y * math.cos(a)) for z, y in points]


def both(make):
    """A part on each side: make(-1) and make(1)."""
    return make(-1) + make(1)


# ---- what the three share -----------------------------------------------------

def pistol_grip():
    """Raked back 14 degrees, 32 x 44 mm: rubber cheeks on a graphite spine, a white strap and a foot."""
    at = (0.021, 0.0675)
    core = [(-0.0205, 0.050), (0.0215, 0.050), (0.0215, 0.020), (0.0195, -0.010), (0.0215, -0.050), (-0.0195, -0.050), (-0.0185, -0.020), (-0.0205, 0.010)]
    cheek = [(-0.0215, 0.038), (0.0120, 0.038), (0.0125, 0.010), (0.0100, -0.012), (0.0120, -0.040), (-0.0205, -0.040), (-0.0195, -0.018), (-0.0215, 0.010)]
    t = [slab("graphite", turned(core, at, -14), 0.0270, bevel=0.0070, segments=3),
         slab("rubber", turned(cheek, at, -14), 0.0318, bevel=0.0075, segments=3),
         slab("graphite", turned([(-0.0215, -0.0440), (0.0235, -0.0440), (0.0235, -0.0530), (-0.0215, -0.0530)], at, -14), 0.0330, bevel=0.0030)]
    t += both(lambda s: [slab("enamel", turned([(0.0135, 0.036), (0.0195, 0.036), (0.0190, 0.010), (0.0172, -0.012), (0.0195, -0.040), (0.0135, -0.040), (0.0116, -0.012), (0.0140, 0.010)], at, -14),
                              0.0016, x=s * 0.0134, bevel=0.0006)])
    for k in range(4):      # finger ribs on the front strap
        t.append(slab("rubber", turned([(-0.0228, 0.026 - k * 0.0130), (-0.0190, 0.027 - k * 0.0130), (-0.0190, 0.019 - k * 0.0130), (-0.0228, 0.020 - k * 0.0130)], at, -14), 0.0200, bevel=0.0016))
    return t


def trigger():
    guard = slab("graphite", [(-0.0680, 0.1130), (-0.0660, 0.0850), (-0.0580, 0.0760), (-0.0200, 0.0760), (-0.0060, 0.0850), (-0.0020, 0.1130)], 0.0110, bevel=0.0016)
    hole = slab("dark", [(-0.0640, 0.1200), (-0.0620, 0.0870), (-0.0560, 0.0800), (-0.0210, 0.0800), (-0.0090, 0.0880), (-0.0060, 0.1200)], 0.05, bevel=0.0020)
    cut([guard], [hole])
    return [guard, slab("steel", [(-0.0340, 0.1120), (-0.0240, 0.1120), (-0.0262, 0.0980), (-0.0318, 0.0850), (-0.0352, 0.0845), (-0.0322, 0.0980)], 0.0072, bevel=0.0014)]


def rail(z0, z1, top, width=0.0205):
    """A toothed rail whose teeth end at `top`."""
    t = [box("graphite", (width - 0.004, 0.0060, z1 - z0), (0, top - 0.0055, (z0 + z1) / 2), 0.0008)]
    n = int((z1 - z0) // 0.0100)
    step = (z1 - z0) / n
    for k in range(n):
        t.append(box("graphite", (width, 0.0048, step * 0.55), (0, top - 0.0024, z0 + step * (k + 0.5)), 0.0010))
    return t


def fore_end(z0, z1, hot=True):
    """The handguard the support hand cradles, 40 x 58 mm: rubber where the fingers lie, white above, the charge seen through its slots."""
    mid, lo, hi = (z0 + z1) / 2, hold.FORE_BELLY, hold.FORE_BELLY + hold.FORE_H
    core = slab("graphite", [(z0, lo + 0.008), (z0, hi), (z1, hi), (z1, lo), (z0 + 0.008, lo)], 0.0340, bevel=0.0040)
    skin = slab("enamel", [(z0 + 0.006, hi - 0.027), (z0 + 0.006, hi - 0.002), (z1 - 0.003, hi - 0.002), (z1 - 0.003, hi - 0.020), (z1 - 0.030, hi - 0.027)], 0.0400, bevel=0.0024)
    n = max(2, round((z1 - z0) / 0.045))
    slots = [slab("dark", [(z - 0.0135, hi - 0.0150), (z - 0.0100, hi - 0.0085), (z + 0.0135, hi - 0.0085), (z + 0.0100, hi - 0.0150)], 0.10, bevel=0.0010)
             for z in (z0 + 0.010 + (z1 - z0 - 0.018) * (k + 0.5) / n for k in range(n))]
    cut([core, skin], slots)
    t = [core, skin, rod("cyan", z0 + 0.012, z1 - 0.006, 0.0050, (0, hi - 0.0118, 0), "z")] if hot else [core, skin]
    grip = slab("rubber", [(z0 + 0.012, lo + 0.0035), (z0 + 0.010, lo + 0.026), (z1 - 0.034, lo + 0.026), (z1 - 0.010, lo + 0.032), (z1 - 0.008, lo + 0.0035)], 0.0390, bevel=0.0060, segments=3)
    k = int((z1 - z0 - 0.040) // 0.0085)
    cut([grip], [box("dark", (0.10, 0.0165, 0.0022), (0, lo + 0.0150, mid + (i - (k - 1) / 2) * 0.0085), 0.0004) for i in range(k)])
    t.append(grip)
    t += both(lambda s: screw((s * 0.0200, hi - 0.0060, z0 + 0.0115), s, 0.0016) + screw((s * 0.0200, hi - 0.0060, z1 - 0.0080), s, 0.0016))
    return t


def crown(z0, z1, r, bore=0.0062, slots=6):
    """A muzzle ring from z0 (back) to z1 (tip), notched, with a lit throat."""
    ring = lathe("steel", [(z0, r - 0.0030), (z0 - 0.0015, r - 0.0012), (z0 - 0.0060, r - 0.0012), (z0 - 0.0075, r), (z1 + 0.0020, r), (z1, r - 0.0020), (z1, bore + 0.0020), (z1 + 0.0022, bore), (z0, bore)],
                 at=(0, BORE, 0), sides=32)
    mid = (z0 - 0.0075 + z1) / 2
    cut([ring], [box("dark", (0.0050, 0.0060, abs(z1 - z0) * 0.42), ((r + 0.0005) * math.sin(a), BORE + (r + 0.0005) * math.cos(a), mid), 0.0010, turn=(0, 0, -math.degrees(a)))
                 for a in ((k + 0.5) * 2 * math.pi / slots for k in range(slots))])
    return [ring, rod("dark", z1 + 0.0200, z1 + 0.0190, bore + 0.0005, (0, BORE, 0), "z"), tube("cyan", z1 + 0.0195, z1 + 0.0180, bore, bore - 0.0016, BORE, 0.0002, sides=16)]


def posts(rear, front, line, foot):
    """Iron sights: two ears at z `rear`, a post at z `front`, their tops on the sight line, three cyan dots. `foot` = the height they stand on, back and front."""
    t = []
    for z, w, h in ((rear, 0.0220, foot[0]), (front, 0.0130, foot[1])):
        top = line - 0.0085
        if top > h:
            t.append(slab("graphite", [(z - 0.0110, h - 0.001), (z - 0.0070, top), (z + 0.0070, top), (z + 0.0110, h - 0.001)], w, bevel=0.0012))
    t += both(lambda s: [slab("graphite", [(rear - 0.0070, line - 0.0095), (rear - 0.0040, line), (rear + 0.0050, line), (rear + 0.0060, line - 0.0095)], 0.0052, x=s * 0.0080, bevel=0.0010),
                         rod("cyan", rear + 0.0050, rear + 0.0059, 0.0012, (s * 0.0080, line - 0.0030, 0), "z", 0.0001)])
    return t + [slab("graphite", [(front - 0.0060, line - 0.0095), (front - 0.0020, line), (front + 0.0040, line), (front + 0.0050, line - 0.0095)], 0.0036, bevel=0.0008),
                rod("cyan", front + 0.0040, front + 0.0050, 0.0013, (0, line - 0.0030, 0), "z", 0.0001)]


def back_plate(p, q, width=0.0250):
    """What an aiming eye looks at: a white plate on the receiver's back from side-view point p up to q, a lamp across it."""
    (z0, y0), (z1, y1) = p, q
    n = math.hypot(z1 - z0, y1 - y0)
    dz, dy = (z1 - z0) / n, (y1 - y0) / n
    oz, oy = dy, -dz        # out of the gun: back and up

    def strip(mat, a, c, w, deep, high, bevel):
        pts = [(a, -deep), (a, high), (c, high), (c, -deep)]
        return slab(mat, [(z0 + dz * u + oz * v, y0 + dy * u + oy * v) for u, v in pts], w, bevel=bevel)
    return [strip("enamel", n * 0.08, n * 0.92, width, 0.002, 0.0014, 0.0009), strip("dark", n * 0.38, n * 0.62, width * 0.66, 0.001, 0.0017, 0.0002),
            strip("cyan", n * 0.44, n * 0.56, width * 0.56, 0.001, 0.0021, 0.0002)]


# ---- the guns: body, magazine, own sights --------------------------------------

def pulse():
    """The Pulse Rifle: the Pulser's older sister. Long white receiver, orange band, charge glowing in the handguard."""
    t = pistol_grip() + trigger() + fore_end(-0.385, -0.196)
    # receiver: graphite, 40 mm over the grip, white shells ahead of it
    upper = slab("graphite", [(-0.186, 0.148), (-0.186, 0.190), (-0.176, 0.1955), (0.052, 0.1955), (0.094, 0.182), (0.100, 0.172), (0.100, 0.136), (0.080, 0.128), (-0.060, 0.128)], 0.0385, bevel=0.0030)
    lower = slab("graphite", [(-0.170, 0.150), (-0.170, 0.098), (-0.160, 0.088), (-0.080, 0.088), (-0.070, 0.108), (0.040, 0.110), (0.066, 0.118), (0.096, 0.132), (0.096, 0.150)], 0.0360, bevel=0.0028)
    t += [upper, lower]
    cut([upper], [slab("dark", [(0.030 + k * 0.012, 0.150), (0.036 + k * 0.012, 0.176), (0.0415 + k * 0.012, 0.176), (0.0355 + k * 0.012, 0.150)], 0.10, bevel=0.0010) for k in range(4)])

    def side(s):
        shell = slab("enamel", [(-0.183, 0.156), (-0.183, 0.183), (-0.174, 0.1905), (-0.030, 0.1905), (-0.016, 0.180), (0.018, 0.180), (0.026, 0.170), (0.020, 0.160), (-0.050, 0.160), (-0.066, 0.146), (-0.150, 0.146), (-0.160, 0.156)],
                     0.0060, x=s * 0.0200, bevel=0.0018)
        plate = slab("enamel", [(-0.166, 0.100), (-0.166, 0.139), (-0.156, 0.147), (-0.150, 0.139), (-0.078, 0.139), (-0.072, 0.122), (-0.084, 0.094), (-0.160, 0.094)], 0.0050, x=s * 0.0190, bevel=0.0016)
        cut([shell], [slab("dark", [(-0.158, 0.1640), (-0.152, 0.1790), (-0.082, 0.1790), (-0.076, 0.1640)], 0.0040, x=s * 0.0230, bevel=0.0012)])
        cut([plate], [slab("dark", [(-0.148, 0.1060), (-0.140, 0.1270), (-0.134, 0.1270), (-0.142, 0.1060)], 0.0060, x=s * 0.0215, bevel=0.0010),
                      slab("dark", [(-0.134, 0.1060), (-0.126, 0.1270), (-0.120, 0.1270), (-0.128, 0.1060)], 0.0060, x=s * 0.0215, bevel=0.0010)])
        r = [shell, plate, slab("cyan", [(-0.150, 0.1690), (-0.147, 0.1745), (-0.088, 0.1745), (-0.085, 0.1690)], 0.0012, x=s * 0.0213, bevel=0.0004)]
        r += [box("graphite", (0.0020, 0.0100, 0.0016), (s * 0.0216, 0.1717, z), 0.0004) for z in (-0.131, -0.1175, -0.104)]
        r += [rod("steel", s * 0.0170, s * 0.0205, 0.0062, (0, 0.1330, -0.0020), "x", 0.0008, 16),            # selector
              slab("steel", [(-0.0045, 0.1350), (-0.0040, 0.1310), (0.0180, 0.1300), (0.0180, 0.1340)], 0.0026, x=s * 0.0212, bevel=0.0008)]
        for z, y in ((-0.176, 0.1640), (-0.060, 0.1700), (0.012, 0.1710)):
            r += screw((s * 0.0230, y, z), s, 0.0020)
        for z, y in ((-0.1590, 0.1330), (-0.0820, 0.1310), (-0.0900, 0.1000)):
            r += screw((s * 0.0215, y, z), s, 0.0018)
        return r
    t += both(side)
    # the orange band where the handguard meets the receiver
    band = slab("orange", [(-0.2000, 0.1140), (-0.2000, 0.1890), (-0.1960, 0.1960), (-0.1880, 0.1960), (-0.1840, 0.1890), (-0.1840, 0.1140), (-0.1880, 0.1110), (-0.1960, 0.1110)], 0.0440, bevel=0.0040)
    t += [band] + both(lambda s: screw((s * 0.0220, 0.1770, -0.1920), s, 0.0026) + screw((s * 0.0220, 0.1260, -0.1920), s, 0.0026))
    # upper handguard and rail
    top = slab("graphite", [(-0.383, 0.172), (-0.378, 0.190), (-0.366, 0.1955), (-0.198, 0.1955), (-0.198, 0.172)], 0.0280, bevel=0.0040)
    cut([top], [slab("dark", [(z - 0.0150, 0.1800), (z - 0.0120, 0.1870), (z + 0.0150, 0.1870), (z + 0.0120, 0.1800)], 0.10, bevel=0.0010) for z in (-0.345, -0.305, -0.265, -0.225)])
    t += [top] + rail(-0.352, 0.030, 0.2025)
    t += both(lambda s: [box("graphite", (0.0016, 0.0022, 0.1000), (s * 0.0195, 0.1420, 0.0200), 0.0006)]
              + screw((s * 0.0193, 0.1860, 0.0560), s, 0.0020) + screw((s * 0.0193, 0.1420, 0.0780), s, 0.0020))
    t += back_plate((0.0930, 0.1823), (0.0530, 0.1952))
    # barrel
    t += [tube("steel", -0.380, -0.408, 0.0115, 0.0062, BORE, 0.0008, sides=24), tube("graphite", -0.383, -0.394, 0.0155, 0.0110, BORE, 0.0014, sides=24)] + crown(-0.397, -0.425, 0.0185)
    t += [rod("graphite", -0.380, -0.399, 0.0060, (0, 0.1300, 0), "z", 0.0012, 16), rod("steel", -0.398, -0.402, 0.0045, (0, 0.1300, 0), "z", 0.0008, 16)]
    # stock: a graphite spine, a white cheek, a rubber pad
    frame = slab("graphite", [(0.094, 0.170), (0.110, 0.166), (0.206, 0.168), (0.212, 0.160), (0.212, 0.074), (0.204, 0.066), (0.186, 0.068), (0.150, 0.116), (0.110, 0.128), (0.094, 0.132)], 0.0300, bevel=0.0040)
    cut([frame], [slab("dark", [(0.140, 0.1370), (0.196, 0.1370), (0.196, 0.0860), (0.187, 0.0880), (0.157, 0.1240)], 0.10, bevel=0.0030)])
    cheek = slab("enamel", [(0.112, 0.1420), (0.116, 0.1690), (0.124, 0.1740), (0.200, 0.1740), (0.206, 0.1680), (0.206, 0.1420)], 0.0370, bevel=0.0060, segments=3)
    t += [frame, cheek, slab("rubber", [(0.2095, 0.1700), (0.2130, 0.1760), (0.2230, 0.1740), (0.2250, 0.1660), (0.2250, 0.0720), (0.2220, 0.0620), (0.2130, 0.0600), (0.2095, 0.0660)], 0.0390, bevel=0.0040, segments=3)]
    cut([t[-1]], [box("dark", (0.10, 0.0030, 0.0040), (0, 0.078 + k * 0.0105, 0.2255), 0.0008) for k in range(9)])
    t += both(lambda s: screw((s * 0.0185, 0.1520, 0.1220), s, 0.0020) + screw((s * 0.0185, 0.1520, 0.1960), s, 0.0020)
              + [slab("graphite", [(0.140, 0.1490), (0.144, 0.1570), (0.180, 0.1570), (0.176, 0.1490)], 0.0020, x=s * 0.0182, bevel=0.0007)])
    return t, magazine((-0.120, 0.0580), 0.115, 0.0340, 0.0540, -8), posts(-0.020, -0.370, 0.220, (0.2020, 0.1950))


def magazine(at, height, width, depth, tilt, cells=5, reach=None):
    """A box magazine about its centre: graphite, white sides, charge windows at the front edge, a rubber foot."""
    h, d = height / 2, depth / 2
    t = [slab("graphite", turned([(-d, h), (d, h), (d, -h + 0.006), (-d, -h + 0.006)], at, tilt), width - 0.0040, bevel=0.0030),
         slab("rubber", turned([(-d - 0.002, -h + 0.0110), (d + 0.002, -h + 0.0110), (d + 0.002, -h), (-d - 0.002, -h)], at, tilt), width + 0.0020, bevel=0.0030)]
    span = reach or height * 0.60
    base = -h + 0.0160

    def side(s):
        r = [slab("enamel", turned([(-d + 0.017, base + span), (d - 0.004, base + span), (d - 0.004, base + 0.006), (d - 0.010, base), (-d + 0.017, base)], at, tilt), 0.0030, x=s * (width / 2 - 0.0015), bevel=0.0010),
             slab("dark", turned([(-d + 0.0055, base + span), (-d + 0.0145, base + span), (-d + 0.0145, base), (-d + 0.0055, base)], at, tilt), 0.0010, x=s * (width / 2 - 0.0018), bevel=0.0003)]
        pitch = span / cells
        for k in range(cells):
            y = base + pitch * (k + 0.5)
            r.append(slab("cyan", turned([(-d + 0.0070, y + pitch * 0.34), (-d + 0.0130, y + pitch * 0.34), (-d + 0.0130, y - pitch * 0.34), (-d + 0.0070, y - pitch * 0.34)], at, tilt), 0.0010, x=s * (width / 2 - 0.0012), bevel=0.0003))
        return r
    return t + both(side)


def bead(z0, y0, z1, y1, x, n):
    """A weld: overlapping steel beads from one side-view point to another."""
    return [rod("steel", x - 0.0007 * (1 if x > 0 else -1), x + 0.0009 * (1 if x > 0 else -1), 0.0023, (0, y0 + (y1 - y0) * k / (n - 1), z0 + (z1 - z0) * k / (n - 1)), "x", 0.0007, 8) for k in range(n)]


def smg():
    """The Scrap SMG: three broken guns welded into one. Odd panels, visible beads, wire stock, a long stick magazine."""
    t = pistol_grip() + trigger() + fore_end(-0.335, -0.196)
    upper = slab("graphite", [(-0.182, 0.146), (-0.182, 0.180), (-0.174, 0.1840), (0.030, 0.1840), (0.042, 0.174), (0.042, 0.128), (0.030, 0.120), (-0.060, 0.120), (-0.060, 0.146)], 0.0385, bevel=0.0030)
    lower = slab("steel", [(-0.150, 0.150), (-0.150, 0.094), (-0.142, 0.086), (-0.076, 0.086), (-0.066, 0.110), (0.030, 0.110), (0.040, 0.120), (0.040, 0.132), (-0.050, 0.132), (-0.060, 0.150)], 0.0365, bevel=0.0026)
    t += [upper, lower]

    def side(s):
        front = slab("enamel", [(-0.180, 0.150), (-0.180, 0.176), (-0.172, 0.1815), (-0.104, 0.1815), (-0.110, 0.150)], 0.0060, x=s * 0.0200, bevel=0.0018)
        cut([front], [slab("dark", [(-0.166, 0.1590), (-0.161, 0.1725), (-0.124, 0.1725), (-0.128, 0.1590)], 0.0040, x=s * 0.0230, bevel=0.0010)])
        back = slab("steel", [(-0.100, 0.1480), (-0.0940, 0.1790), (0.024, 0.1790), (0.034, 0.1700), (0.034, 0.1520), (0.024, 0.1480)], 0.0040, x=s * 0.0190, bevel=0.0014)
        cut([back], [slab("dark", [(-0.020 + k * 0.011, 0.1560), (-0.016 + k * 0.011, 0.1720), (-0.0105 + k * 0.011, 0.1720), (-0.0145 + k * 0.011, 0.1560)], 0.0040, x=s * 0.0215, bevel=0.0008) for k in range(4)])
        well = slab("enamel", [(-0.147, 0.097), (-0.147, 0.139), (-0.084, 0.139), (-0.074, 0.118), (-0.082, 0.091), (-0.141, 0.091)], 0.0040, x=s * 0.0190, bevel=0.0014)
        r = [front, back, well, slab("cyan", [(-0.1590, 0.1635), (-0.1565, 0.1685), (-0.1300, 0.1685), (-0.1325, 0.1635)], 0.0012, x=s * 0.0213, bevel=0.0004),
             slab("graphite", [(-0.126, 0.104), (-0.126, 0.127), (-0.098, 0.127), (-0.092, 0.115), (-0.098, 0.104)], 0.0018, x=s * 0.0213, bevel=0.0008)]
        r += bead(-0.1085, 0.1510, -0.0990, 0.1800, s * 0.0212, 9) + bead(-0.1440, 0.1440, -0.0800, 0.1440, s * 0.0190, 16)
        for z, y in ((-0.1740, 0.1550), (-0.0880, 0.1535), (0.0270, 0.1650)):
            r += screw((s * (0.0230 if z < -0.11 else 0.0210), y, z), s, 0.0019)
        for z, y in ((-0.1410, 0.1330), (-0.0860, 0.1310), (-0.0880, 0.0970), (-0.1410, 0.0970)):
            r += screw((s * 0.0210, y, z), s, 0.0017)
        r += [rod("steel", s * 0.0170, s * 0.0205, 0.0060, (0, 0.1270, -0.0020), "x", 0.0008, 16), slab("steel", [(-0.0045, 0.1290), (-0.0040, 0.1250), (0.0170, 0.1240), (0.0170, 0.1280)], 0.0026, x=s * 0.0212, bevel=0.0008)]
        return r + [rod("steel", 0.030, 0.186, 0.0052, (s * 0.0, 0.1400 if s > 0 else 0.1000, 0), "z", 0.0010, 14)]     # the wire stock, one bar a side
    t += both(side)
    t += [box("graphite", (0.0300, 0.0520, 0.0140), (0, 0.1200, 0.0440), 0.0030), box("graphite", (0.0180, 0.0560, 0.0100), (0, 0.1200, 0.1780), 0.0030),
          slab("rubber", [(0.1770, 0.1500), (0.1810, 0.1560), (0.1900, 0.1540), (0.1920, 0.1470), (0.1920, 0.0930), (0.1890, 0.0850), (0.1810, 0.0840), (0.1770, 0.0900)], 0.0320, bevel=0.0040, segments=3),
          box("enamel", (0.0200, 0.0150, 0.0600), (0, 0.1400, 0.1300), 0.0060)]
    cut([t[-2]], [box("dark", (0.10, 0.0030, 0.0040), (0, 0.098 + k * 0.0105, 0.1925), 0.0008) for k in range(5)])
    t += back_plate((0.0420, 0.1500), (0.0420, 0.1740))
    # charging handle, right side
    t += [box("steel", (0.0120, 0.0100, 0.0180), (0.0270, 0.1640, -0.0860), 0.0020), box("rubber", (0.0080, 0.0130, 0.0220), (0.0350, 0.1640, -0.0860), 0.0026)]
    # an orange clamp holds the handguard on
    t += [slab("orange", [(-0.2000, 0.1140), (-0.2000, 0.1800), (-0.1960, 0.1850), (-0.1850, 0.1850), (-0.1810, 0.1800), (-0.1810, 0.1140), (-0.1850, 0.1110), (-0.1960, 0.1110)], 0.0440, bevel=0.0040)]
    t += both(lambda s: screw((s * 0.0220, 0.1720, -0.1905), s, 0.0028) + screw((s * 0.0220, 0.1240, -0.1905), s, 0.0028))
    top = slab("graphite", [(-0.345, 0.172), (-0.340, 0.180), (-0.330, 0.1840), (-0.199, 0.1840), (-0.199, 0.172)], 0.0280, bevel=0.0035)
    t += [top] + rail(-0.310, 0.020, 0.1875)
    shroud = tube("graphite", -0.330, -0.386, 0.0175, 0.0125, BORE, 0.0014, sides=24)
    cut([shroud], [slab("dark", [(z - 0.005, 0.1525), (z - 0.005, 0.1575), (z + 0.005, 0.1575), (z + 0.005, 0.1525)], 0.10, bevel=0.0010) for z in (-0.347, -0.363)]
        + [box("dark", (0.0050, 0.0300, 0.0100), (0, BORE + 0.012, z), 0.0010) for z in (-0.347, -0.363)])
    t += [shroud, tube("steel", -0.330, -0.392, 0.0090, 0.0062, BORE, 0.0006, sides=20), box("graphite", (0.0220, 0.0080, 0.0420), (0, 0.1415, -0.3600), 0.0016)] + crown(-0.376, -0.400, 0.0160)
    return t, magazine((-0.100, 0.030), 0.180, 0.0320, 0.0450, -4, cells=10), posts(-0.040, -0.330, 0.212, (0.1870, 0.1835))


def dmr():
    """The Longshot DMR: full stock, long fluted barrel with a brake, its own scope, a bipod folded under the barrel."""
    t = pistol_grip() + trigger() + fore_end(-0.410, -0.236)
    upper = slab("graphite", [(-0.226, 0.146), (-0.226, 0.188), (-0.216, 0.1925), (0.070, 0.1925), (0.098, 0.182), (0.108, 0.170), (0.108, 0.136), (0.090, 0.126), (-0.060, 0.126)], 0.0385, bevel=0.0030)
    lower = slab("graphite", [(-0.176, 0.150), (-0.176, 0.096), (-0.168, 0.088), (-0.074, 0.088), (-0.066, 0.108), (0.040, 0.110), (0.070, 0.116), (0.104, 0.130), (0.104, 0.150)], 0.0360, bevel=0.0028)
    t += [upper, lower]

    def side(s):
        shell = slab("enamel", [(-0.223, 0.152), (-0.223, 0.181), (-0.214, 0.1880), (0.056, 0.1880), (0.076, 0.176), (0.070, 0.164), (-0.040, 0.164), (-0.062, 0.146), (-0.215, 0.146)], 0.0060, x=s * 0.0200, bevel=0.0018)
        cut([shell], [slab("dark", [(-0.204, 0.1580), (-0.197, 0.1770), (-0.094, 0.1770), (-0.080, 0.1580)], 0.0040, x=s * 0.0230, bevel=0.0012)])
        plate = slab("enamel", [(-0.172, 0.099), (-0.172, 0.139), (-0.080, 0.139), (-0.071, 0.120), (-0.080, 0.093), (-0.166, 0.093)], 0.0050, x=s * 0.0190, bevel=0.0016)
        cut([plate], [slab("dark", [(-0.160, 0.1060), (-0.160, 0.1130), (-0.092, 0.1130), (-0.088, 0.1060)], 0.0060, x=s * 0.0215, bevel=0.0010),
                      slab("dark", [(-0.160, 0.1200), (-0.160, 0.1270), (-0.086, 0.1270), (-0.083, 0.1200)], 0.0060, x=s * 0.0215, bevel=0.0010)])
        r = [shell, plate]
        for k in range(5):        # five heavy charges in line
            z = -0.1900 + k * 0.0205
            r.append(slab("cyan", [(z - 0.0065, 0.1635), (z - 0.0045, 0.1715), (z + 0.0085, 0.1715), (z + 0.0065, 0.1635)], 0.0012, x=s * 0.0213, bevel=0.0004))
        r += [rod("steel", s * 0.0170, s * 0.0205, 0.0062, (0, 0.1330, -0.0020), "x", 0.0008, 16), slab("steel", [(-0.0045, 0.1350), (-0.0040, 0.1310), (0.0180, 0.1300), (0.0180, 0.1340)], 0.0026, x=s * 0.0212, bevel=0.0008)]
        for z, y in ((-0.2150, 0.1540), (-0.0660, 0.1700), (0.0600, 0.1740)):
            r += screw((s * 0.0230, y, z), s, 0.0020)
        for z, y in ((-0.1660, 0.1330), (-0.0800, 0.1330), (-0.0820, 0.0990), (-0.1660, 0.0990)):
            r += screw((s * 0.0215, y, z), s, 0.0018)
        return r + [box("graphite", (0.0016, 0.0022, 0.0900), (s * 0.0195, 0.1450, 0.0350), 0.0006)]
    t += both(side)
    t += back_plate((0.0975, 0.1822), (0.0710, 0.1921))
    # bolt, right side
    t += [rod("steel", 0.0180, 0.0400, 0.0042, (0, 0.1560, 0.0180), "x", 0.0008, 14), lathe("rubber", [(0.0380, 0), (0.0380, 0.0060), (0.0400, 0.0078), (0.0480, 0.0078), (0.0500, 0.0060), (0.0500, 0)], at=(0, 0.1560, 0.0180), axis="x", sides=18, closed=False)]
    t += [slab("orange", [(-0.2400, 0.1140), (-0.2400, 0.1870), (-0.2360, 0.1930), (-0.2280, 0.1930), (-0.2240, 0.1870), (-0.2240, 0.1140), (-0.2280, 0.1110), (-0.2360, 0.1110)], 0.0440, bevel=0.0040)]
    t += both(lambda s: screw((s * 0.0220, 0.1760, -0.2320), s, 0.0026) + screw((s * 0.0220, 0.1260, -0.2320), s, 0.0026))
    top = slab("graphite", [(-0.408, 0.170), (-0.398, 0.184), (-0.380, 0.1905), (-0.238, 0.1905), (-0.238, 0.170)], 0.0280, bevel=0.0040)
    cut([top], [slab("dark", [(z - 0.0150, 0.1775), (z - 0.0120, 0.1845), (z + 0.0150, 0.1845), (z + 0.0120, 0.1775)], 0.10, bevel=0.0010) for z in (-0.368, -0.324, -0.280)])
    t += [top] + rail(-0.215, 0.055, 0.2050) + [box("graphite", (0.0160, 0.0080, 0.2600), (0, 0.1960, -0.0800), 0.0010)]
    # barrel: a white sleeve, flutes, lit rings, the brake
    barrel = tube("steel", -0.400, -0.752, 0.0120, 0.0062, BORE, 0.0008, sides=32)
    cut([barrel], [box("dark", (0.0036, 0.0060, 0.1500), (0.0135 * math.sin(a), BORE + 0.0135 * math.cos(a), -0.640), 0.0010, turn=(0, 0, -math.degrees(a))) for a in (k * math.pi / 3 for k in range(6))])
    sleeve = tube("enamel", -0.418, -0.540, 0.0168, 0.0120, BORE, 0.0016, sides=32)
    cut([sleeve], [box("dark", (0.0060, 0.0100, 0.0240), (0.0175 * math.sin(a), BORE + 0.0175 * math.cos(a), z), 0.0020, turn=(0, 0, -math.degrees(a))) for a in (math.pi / 6 + k * math.pi / 3 for k in range(6)) for z in (-0.448, -0.480, -0.512)])
    t += [barrel, tube("cyan", -0.424, -0.534, 0.0126, 0.0100, BORE, 0.0003, sides=20), sleeve, tube("graphite", -0.406, -0.420, 0.0185, 0.0115, BORE, 0.0016, sides=32), tube("graphite", -0.538, -0.548, 0.0180, 0.0115, BORE, 0.0016, sides=32)]
    brake = box("graphite", (0.0380, 0.0320, 0.0480), (0, BORE, -0.7630), 0.0050)
    cut([brake], [rod("dark", -0.70, -0.80, 0.0072, (0, BORE, 0), "z", sides=20)] + [box("dark", (0.10, 0.0150, 0.0080), (0, BORE, z), 0.0018, turn=(-18, 0, 0)) for z in (-0.7520, -0.7665)])
    t += [brake, lathe("steel", [(-0.7850, 0.0140), (-0.7870, 0.0148), (-0.7900, 0.0136), (-0.7900, 0.0095), (-0.7860, 0.0072), (-0.7850, 0.0072)], at=(0, BORE, 0), sides=24)]
    # bipod, folded back under the barrel
    t += [box("graphite", (0.0300, 0.0160, 0.0220), (0, 0.1360, -0.4200), 0.0030)]
    t += both(lambda s: [rod("graphite", -0.418, -0.500, 0.0050, (s * 0.0095, 0.1300, 0), "z", 0.0010, 14), rod("steel", -0.498, -0.524, 0.0036, (s * 0.0095, 0.1300, 0), "z", 0.0006, 12),
                         rod("rubber", -0.520, -0.533, 0.0058, (s * 0.0095, 0.1300, 0), "z", 0.0014, 14)] + screw((s * 0.0150, 0.1360, -0.4200), s, 0.0028))
    # stock: thumb slot, white cheek riser, rubber pad
    frame = slab("graphite", [(0.100, 0.172), (0.112, 0.168), (0.262, 0.166), (0.268, 0.158), (0.268, 0.062), (0.258, 0.054), (0.226, 0.056), (0.160, 0.104), (0.116, 0.122), (0.100, 0.130)], 0.0320, bevel=0.0045)
    cut([frame], [slab("dark", [(0.158, 0.1260), (0.244, 0.1260), (0.244, 0.0760), (0.232, 0.0760), (0.176, 0.1140)], 0.10, bevel=0.0035)])
    pad = slab("rubber", [(0.2655, 0.1700), (0.2690, 0.1760), (0.2780, 0.1740), (0.2800, 0.1660), (0.2800, 0.0580), (0.2770, 0.0470), (0.2690, 0.0450), (0.2655, 0.0510)], 0.0400, bevel=0.0040, segments=3)
    cut([pad], [box("dark", (0.10, 0.0030, 0.0040), (0, 0.062 + k * 0.0110, 0.2805), 0.0008) for k in range(10)])
    t += [frame, pad, slab("enamel", [(0.118, 0.1360), (0.122, 0.1770), (0.130, 0.1850), (0.206, 0.1850), (0.222, 0.1740), (0.258, 0.1700), (0.258, 0.1360)], 0.0385, bevel=0.0065, segments=3)]
    t += both(lambda s: screw((s * 0.0193, 0.1460, 0.1300), s, 0.0022) + screw((s * 0.0193, 0.1460, 0.2460), s, 0.0022)
              + [slab("graphite", [(0.150, 0.1500), (0.155, 0.1600), (0.222, 0.1600), (0.217, 0.1500)], 0.0020, x=s * 0.0190, bevel=0.0007)])
    return t, magazine((-0.120, 0.080), 0.070, 0.0380, 0.0680, 0, cells=2, reach=0.024), long_scope()


def long_scope():
    """The Longshot's own glass: a 250 mm tube on two rings, a cross and a dot at the front, clear from the eye."""
    y, bore = 0.245, 0.0165
    t = [lathe("graphite", [(0.0460, 0.0225), (0.0445, 0.0240), (0.0180, 0.0240), (0.0060, 0.0190), (-0.1450, 0.0190), (-0.1620, 0.0262), (-0.2060, 0.0262), (-0.2080, 0.0248), (-0.2080, 0.0222), (-0.1800, bore), (0.0460, bore)], at=(0, y, 0)),
         tube("rubber", 0.0500, 0.0330, 0.0248, 0.0178, y, 0.0016), tube("enamel", -0.1680, -0.1960, 0.0274, 0.0255, y, 0.0010), tube("steel", 0.0300, 0.0265, 0.0250, 0.0235, y, 0.0006)]
    block = box("graphite", (0.0320, 0.0200, 0.0340), (0, y + 0.0090, -0.0800), 0.0032)
    cut([block], [rod("dark", 0.05, -0.20, 0.0178, (0, y, 0), "z", sides=32)])
    t.append(block)
    for ax, at in (("y", (0, y + 0.0185, -0.0800)), ("x", (0.0155, y + 0.0030, -0.0800))):
        t += [rod("graphite", 0, 0.0050, 0.0100, at, ax, sides=20), rod("steel", 0.0050, 0.0120, 0.0090, at, ax, 0.0009, 20), rod("graphite", 0.0116, 0.0126, 0.0036, at, ax, 0.0002, 12)]
    t += [box("cyan", (0.0006, 0.0022, 0.0120), (-0.0162, y + 0.0110, -0.0800), 0.0002)]
    for z in (-0.0250, -0.1300):
        t += [tube("graphite", z + 0.0075, z - 0.0075, 0.0222, 0.0185, y, 0.0010), box("graphite", (0.0170, 0.0220, 0.0140), (0, 0.2140, z), 0.0016), box("graphite", (0.0260, 0.0090, 0.0170), (0, 0.2040, z), 0.0018)]
        t += both(lambda s: [box("graphite", (0.0064, 0.0090, 0.0120), (s * 0.0230, y, z), 0.0012)] + screw((s * 0.0262, y, z), s, 0.0022) + screw((s * 0.0130, 0.2040, z), s, 0.0020))
    for w, h in ((0.0008, 0.0340), (0.0340, 0.0008)):
        t.append(box("dark", (w, h, 0.0006), (0, y, -0.1800), 0))
    return t + [box("red", (0.0020, 0.0020, 0.0010), (0, y, -0.1800), 0.0002), lens(rod("dark", -0.2000, -0.2010, 0.0225, (0, y, 0), "z", 0.0001, 32))]


SAND, FROST = "dune", "frost"
SKINS = {     # paint name -> colour, worn colour (metal, roughness and grain stay)
    SAND: {"enamel": ((0.42, 0.29, 0.15), (0.17, 0.15, 0.12)), "graphite": ((0.085, 0.060, 0.038), (0.36, 0.31, 0.25)), "orange": ((0.20, 0.035, 0.030), (0.20, 0.17, 0.15))},
    FROST: {"enamel": ((0.56, 0.66, 0.74), (0.20, 0.23, 0.26)), "graphite": ((0.095, 0.120, 0.150), (0.42, 0.46, 0.50)), "orange": ((0.030, 0.190, 0.420), (0.20, 0.22, 0.25))},
}
GUNS = {"weapon.pulse": ("pulse.glb", pulse, None), "weapon.smg": ("smg.glb", smg, None), "weapon.dmr": ("dmr.glb", dmr, None),
        "weapon.pulse.dune": ("pulse_dune.glb", pulse, SAND), "weapon.smg.frost": ("smg_frost.glb", smg, FROST)}


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    for item in args[1:] or GUNS:
        file, build, skin = GUNS[item]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        saved = dict(parts.PAINTS)
        parts.PAINTS.update({k: (*two, *saved[k][2:]) for k, two in SKINS.get(skin, {}).items()})
        groups = []
        for name, made in zip(("body", "magazine", "irons"), build()):
            bi.activate(*made)
            bpy.ops.object.join()
            o = bpy.context.object
            o.name = o.data.name = name
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
            o.modifiers.new("tri", "TRIANGULATE")
            bpy.ops.object.modifier_apply(modifier="tri")
            groups.append(o)
        bi.unwrap(groups, 0.002)
        bake(groups, ATLAS)
        parts.PAINTS.clear()
        parts.PAINTS.update(saved)
        root = bpy.data.objects.new(item, None)
        bpy.context.collection.objects.link(root)
        for o in groups:
            o.parent = root       # origin at the gun's: the client moves the magazine by its position
        base = ".".join(item.split(".")[:2])     # a skin has its gun's points
        nodes = next(w for w in hold.WEAPONS if w[0] == base)[3]
        for name, at in {**nodes, **hold.SOCKETS[base]}.items():
            e = bpy.data.objects.new(name, None)
            bpy.context.collection.objects.link(e)
            e.location, e.parent = b(at), root
        bpy.ops.object.select_all(action="SELECT")
        out = os.path.join(args[0], file)
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_image_format="JPEG", export_jpeg_quality=90,
                                  export_apply=True, export_animations=False)
        print("GUN", item, {o.name: bi.tris(o) for o in groups}, os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main()
