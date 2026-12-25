"""The hand tools (docs/visual/ITEM_SET.md), built from parts.py: painted and baked, no source file.

art/tools/items.sh tools weapons tool.drill tool.drill.mk2 ...

Frame: -Z forward, +Y up, the working axis at y = 0.085, `grip` where the fist closes and `muzzle` the working tip.
What turns on a drill is its own node, `bit`, with its origin on the axis: the client spins it.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_item as bi  # noqa: E402
import parts  # noqa: E402
from melee import both, curve, haft, inset, mesh, pipe, wrap  # noqa: E402
from parts import b, bake, box, cut, lathe, rod, screw, slab, tube  # noqa: E402

AXIS = 0.085
parts.PATCHY = True
parts.PAINTS.update({
    "rust": ((0.125, 0.050, 0.024), (0.34, 0.31, 0.28), 0.35, 0.80, 0.42, 420, 0.30),
    "copper": ((0.46, 0.17, 0.075), (0.70, 0.36, 0.20), 0.95, 0.38, 0.26, 900, 0.03),
})


# ---- shapes ----------------------------------------------------------------

def facing(mat, outline, z, thick, bevel=0.0015, segments=0):
    """A plate seen from ahead: (x, y) points, `thick` along z about z."""
    o = slab(mat, outline, thick, 0, bevel, segments)
    o.data.transform(Matrix.Translation(b((0, 0, z))) @ Matrix.Rotation(math.pi / 2, 4, "Z"))
    return o


def circle(r, n, x=0.0, y=AXIS, turn=0.0):
    return [(x + r * math.cos(turn + 2 * math.pi * k / n), y + r * math.sin(turn + 2 * math.pi * k / n)) for k in range(n)]


def gear(mat, r, teeth, z, thick, x=0.0, y=AXIS, turn=0.0):
    pts = []
    for k in range(teeth):
        for u, e in ((0.0, r - 0.0040), (0.26, r - 0.0040), (0.38, r), (0.76, r), (0.88, r - 0.0040)):
            a = turn + 2 * math.pi * (k + u) / teeth
            pts.append((x + e * math.cos(a), y + e * math.sin(a)))
    return facing(mat, pts, z, thick, 0.0004)


def twisted(mat, z0, z1, r, turns, depth, steps, point, sides=18, lobes=2, back=0.004):
    """A fluted bar from z0 forward to z1, its last `point` metres ground to a tip."""
    bm, rings = bmesh.new(), []
    for k in range(steps + 1):
        z = z0 + (z1 - z0) * k / steps
        left = abs(z1 - z)
        e = r * min(1.0, 0.04 + left / point) if point else r
        turn = 2 * math.pi * turns * k / steps
        ring = []
        for i in range(sides):
            a = 2 * math.pi * i / sides
            flute = max(0.0, math.cos(lobes * a)) ** 0.7
            q = e * (1 - depth * flute)
            ring.append(bm.verts.new(b((q * math.cos(a + turn), AXIS + q * math.sin(a + turn), z))))
        rings.append(ring)
    for p, q in zip(rings, rings[1:]):
        for i in range(sides):
            bm.faces.new((p[i], p[(i + 1) % sides], q[(i + 1) % sides], q[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return mesh("bar", bm, [mat])


def round_(mat, profile, sides=32, closed=False, y=AXIS, x=0.0):
    return lathe(mat, profile, at=(x, y, 0), sides=sides, closed=closed)


def raked(points, at, degrees=-13):
    a = math.radians(-degrees)
    return [(at[0] + z * math.cos(a) - y * math.sin(a), at[1] + z * math.sin(a) + y * math.cos(a)) for z, y in points]


def pistol(z, top=0.060, low=-0.014):
    """The grip a fist closes on, 32 x 44 mm, raked back; its trigger."""
    at, h0, h1 = (z, 0.0300), low - 0.0300, top - 0.0300
    t = [slab("graphite", raked([(-0.0205, h1), (0.0215, h1), (0.0215, 0.012), (0.0195, -0.012), (0.0215, h0), (-0.0195, h0), (-0.0185, -0.018), (-0.0205, 0.006)], at), 0.0270, bevel=0.0070, segments=3)]
    cheek = slab("rubber", raked([(-0.0212, h1 - 0.006), (0.0130, h1 - 0.006), (0.0130, 0.006), (0.0105, -0.014), (0.0125, h0 + 0.004), (-0.0202, h0 + 0.004), (-0.0192, -0.018), (-0.0212, 0.004)], at), 0.0318, bevel=0.0075, segments=3)
    cut([cheek], [slab("rubber", raked([(-0.030, y), (0.004, y), (0.004, y + 0.0022), (-0.030, y + 0.0022)], at), 0.05, bevel=0.0001) for y in (h0 + 0.012 + 0.0085 * k for k in range(6))])
    f = z - 0.0265
    t += [cheek, slab("graphite", curve([(f, top + 0.004), (f - 0.0050, top - 0.008), (f - 0.0030, top - 0.020), (f - 0.0075, top - 0.030)], 7) + curve([(f - 0.0035, top - 0.030), (f + 0.0020, top - 0.018), (f + 0.0010, top - 0.006), (f + 0.0070, top + 0.004)], 7),
                       0.0120, bevel=0.0014)]
    return t


def cell(z0, z1, y0, y1, width, lamps):
    """The battery under the grip: graphite, a white tray, rubber feet, its charge at the back and sides."""
    m = (z0 + z1) / 2
    t = [slab("graphite", [(z0, y0 + 0.004), (z0, y1 - 0.003), (z0 + 0.008, y1), (z1 - 0.004, y1), (z1, y1 - 0.004), (z1, y0 + 0.004), (z1 - 0.004, y0), (z0 + 0.004, y0)], width, bevel=0.0036, segments=2),
         box("rubber", (width - 0.012, 0.0030, z1 - z0 - 0.016), (0, y0 - 0.0008, m), 0.0012)]

    def side(s):
        r = [slab("enamel", [(z0 + 0.008, y0 + 0.007), (z0 + 0.008, y1 - 0.008), (z0 + 0.012, y1 - 0.005), (z1 - 0.010, y1 - 0.005), (z1 - 0.006, y1 - 0.009), (z1 - 0.006, y0 + 0.007)], 0.0030, x=s * (width / 2 + 0.0002), bevel=0.0010)]
        r += [box("dark", (0.0012, 0.0070, 0.0070 * lamps + 0.004), (s * (width / 2 + 0.0014), (y0 + y1) / 2, m + 0.006), 0.0003)]
        r += [box("cyan", (0.0012, 0.0040, 0.0044), (s * (width / 2 + 0.0019), (y0 + y1) / 2, m + 0.006 + (k - (lamps - 1) / 2) * 0.0070), 0.0003) for k in range(lamps)]
        return r + screw((s * (width / 2 + 0.0016), (y0 + y1) / 2, z0 + 0.0150), s, 0.0021)
    t += both(side)
    return t + [box("steel", (0.0180, 0.0050, 0.0060), (0, y1 - 0.0060, z0 - 0.0010), 0.0016)]


def stud(x, y, z, r=0.0024):
    """A socket-head screw in a face that looks back at the one who holds the tool."""
    return [rod("steel", z - 0.0010, z + 0.0008, r, (x, y, 0), "z", 0.0004, 8), rod("dark", z + 0.0007, z + 0.0010, r * 0.5, (x, y, 0), "z", 0, 6)]


# ---- the five ------------------------------------------------------------------

def drill():
    """Hand Drill, the TOOL item for iron and salvage work: 0.49 m along -Z, white motor housing, orange torque collar, keyless chuck, fluted bit, battery under the grip. Nodes `grip` (where the right hand holds it), `muzzle` (the bit's tip), `bit` (chuck and bit, turned by the client about the working axis)."""
    z = 0.030
    t = pistol(z) + cell(-0.022, 0.082, -0.044, -0.012, 0.0500, 4)
    body = haft("enamel", [(-0.0900, 0.0300, 0.0310, AXIS), (-0.0880, 0.0325, 0.0335, AXIS), (-0.0600, 0.0345, 0.0355, AXIS + 0.001), (0.0600, 0.0345, 0.0360, AXIS + 0.002), (0.0980, 0.0325, 0.0345, AXIS + 0.002), (0.1010, 0.0300, 0.0320, AXIS + 0.002)], 36, 2.5)
    cut([body], [slab("dark", [(0.058 + k * 0.0085, 0.066), (0.0605 + k * 0.0085, 0.108), (0.0640 + k * 0.0085, 0.108), (0.0615 + k * 0.0085, 0.066)], 0.12, bevel=0.0008) for k in range(4)])
    t.append(body)
    t += [haft("graphite", [(-0.0800, 0.0280, 0.0280, AXIS), (0.0980, 0.0290, 0.0300, AXIS + 0.001)], 24),
          haft("graphite", [(0.0990, 0.0310, 0.0330, AXIS + 0.002), (0.1010, 0.0335, 0.0355, AXIS + 0.002), (0.1220, 0.0330, 0.0350, AXIS + 0.002), (0.1290, 0.0300, 0.0320, AXIS + 0.002), (0.1310, 0.0270, 0.0290, AXIS + 0.002)], 32, 2.4)]
    cut([t[-1]], [box("dark", (0.0036, 0.0120, 0.0160), (0.0355 * math.cos(q), AXIS + 0.002 + 0.0370 * math.sin(q), 0.1130), 0.0010, turn=(0, 0, math.degrees(q) - 90)) for q in (2 * math.pi * k / 12 for k in range(12))])
    # what its user looks at: a white end plate, the motor's vent, a lamp, four screws
    face = facing("enamel", [(x, y + AXIS + 0.002) for x, y in ((-0.0230, -0.0150), (-0.0230, 0.0150), (-0.0150, 0.0230), (0.0150, 0.0230), (0.0230, 0.0150), (0.0230, -0.0150), (0.0150, -0.0230), (-0.0150, -0.0230))], 0.1320, 0.0070, 0.0016)
    cut([face], [box("dark", (w, 0.0032, 0.0100), (0, AXIS - 0.0010 + (k - 1.5) * 0.0062, 0.1360), 0.0010) for k, w in enumerate((0.0200, 0.0270, 0.0270, 0.0270))])
    t += [face, box("dark", (0.0160, 0.0050, 0.0010), (0, AXIS + 0.0175, 0.1357), 0.0003), box("cyan", (0.0120, 0.0024, 0.0010), (0, AXIS + 0.0175, 0.1361), 0.0003)]
    for x in (-0.0185, 0.0185):
        t += stud(x, AXIS + 0.0140, 0.1355) + stud(x, AXIS - 0.0110, 0.1355)
    # the frame the grip grows out of, a seam along the back, a rubber bumper
    t += [slab("graphite", [(-0.0560, 0.0700), (-0.0500, 0.0520), (0.0000, 0.0500), (0.0560, 0.0500), (0.0760, 0.0560), (0.0900, 0.0720)], 0.0480, bevel=0.0060, segments=3),
          slab("graphite", [(-0.0780, 0.1190), (-0.0700, 0.1245), (0.0800, 0.1255), (0.0900, 0.1190)], 0.0220, bevel=0.0024)]
    cut([t[-1]], [box("dark", (0.0300, 0.0030, 0.0030), (0, 0.1258, -0.0500 + k * 0.0100), 0.0008) for k in range(11)])

    def side(s):
        plate = slab("graphite", [(-0.0660, 0.0800), (-0.0600, 0.1000), (0.0380, 0.1000), (0.0440, 0.0940), (0.0380, 0.0780), (-0.0580, 0.0740)], 0.0040, x=s * 0.0338, bevel=0.0012)
        r = [plate, slab("enamel", [(-0.0540, 0.0840), (-0.0510, 0.0945), (0.0140, 0.0945), (0.0110, 0.0840)], 0.0016, x=s * 0.0360, bevel=0.0006)]
        r += [box("graphite", (0.0010, 0.0060, 0.0018), (s * 0.0369, 0.0893, z_), 0.0003) for z_ in (-0.044, -0.038, -0.032, -0.026)]
        for z_, y in ((-0.0560, 0.0800), (0.0320, 0.0890)):
            r += screw((s * 0.0358, y, z_), s, 0.0021)
        return r
    t += both(side)
    t += [rod("steel", -0.0370, 0.0370, 0.0050, (0, 0.0640, -0.0080), "x", 0.0010, 14)]        # direction button, through both sides
    # gearbox and collar
    t += [round_("graphite", [(-0.0860, 0), (-0.0860, 0.0310), (-0.0880, 0.0330), (-0.1080, 0.0330), (-0.1100, 0.0310), (-0.1380, 0.0290), (-0.1400, 0.0265), (-0.1400, 0)])]
    collar = round_("orange", [(-0.1090, 0.0250), (-0.1090, 0.0335), (-0.1110, 0.0355), (-0.1300, 0.0345), (-0.1330, 0.0320), (-0.1330, 0.0250)], 36, True)
    cut([collar], [box("dark", (0.0036, 0.0036, 0.0150), (0.0362 * math.cos(a), AXIS + 0.0362 * math.sin(a), -0.1230), 0.0008, turn=(0, 0, 0)) for a in (2 * math.pi * k / 18 for k in range(18))])
    t += [collar, box("cyan", (0.0100, 0.0040, 0.0030), (0, 0.0505, -0.0905), 0.0010), box("graphite", (0.0180, 0.0100, 0.0180), (0, 0.0520, -0.0800), 0.0030)]
    chuck = round_("steel", [(-0.1390, 0), (-0.1390, 0.0225), (-0.1410, 0.0245), (-0.1600, 0.0245), (-0.1620, 0.0225), (-0.1650, 0.0225), (-0.1670, 0.0250), (-0.1920, 0.0250), (-0.1940, 0.0235), (-0.2160, 0.0140), (-0.2180, 0.0110), (-0.2180, 0)], 36)
    cut([chuck], [box("dark", (0.0030, 0.0030, 0.0190), (0.0255 * math.cos(a), AXIS + 0.0255 * math.sin(a), -0.1800), 0.0008) for a in (2 * math.pi * k / 12 for k in range(12))]
        + [box("dark", (0.0040, 0.0120, 0.0300), (0.0180 * math.cos(a), AXIS + 0.0180 * math.sin(a), -0.2140), 0.0006, turn=(0, 0, math.degrees(a) - 90)) for a in (2 * math.pi * k / 3 + 0.3 for k in range(3))])
    bit = [chuck, round_("steel", [(-0.2100, 0), (-0.2100, 0.0080), (-0.2280, 0.0080), (-0.2280, 0)], 16), twisted("edge", -0.2260, -0.3500, 0.0115, 2.6, 0.42, 34, 0.0130)]
    return t, dict(grip=(0, 0.035, 0.030), muzzle=(0, AXIS, -0.3500)), bit


def mk2():
    """Drill Mk II, the TOOL item that bites copper: 0.49 m along -Z, an armoured housing on a graphite frame, side handle, lit drive ring, toothed core bit. Nodes `grip` (where the right hand holds it), `muzzle` (the crown's front), `bit` (the core bit, turned by the client about the working axis)."""
    t = pistol(0.030) + cell(-0.034, 0.098, -0.050, -0.012, 0.0600, 6)
    frame = slab("graphite", [(-0.1250, 0.0560), (-0.1250, 0.1140), (-0.1150, 0.1240), (0.0900, 0.1240), (0.1250, 0.1080), (0.1330, 0.0940), (0.1330, 0.0640), (0.1200, 0.0520), (-0.0400, 0.0480), (-0.1100, 0.0460)], 0.0620, bevel=0.0070, segments=2)
    cut([frame], [box("dark", (0.0460, 0.0036, 0.0200), (0, 0.0690 + k * 0.0085, 0.1360), 0.0010) for k in range(4)])
    t.append(frame)

    def side(s):
        armour = slab("enamel", [(-0.1150, 0.0660), (-0.1150, 0.1080), (-0.1050, 0.1180), (-0.0050, 0.1180), (0.0100, 0.1060), (0.0100, 0.0900), (-0.0140, 0.0660)], 0.0100, x=s * 0.0330, bevel=0.0030)
        rear = slab("enamel", [(0.0200, 0.0920), (0.0200, 0.1080), (0.0120, 0.1180), (0.0860, 0.1180), (0.1160, 0.1040), (0.1220, 0.0920), (0.1220, 0.0680), (0.1120, 0.0590), (0.0000, 0.0590)], 0.0070, x=s * 0.0320, bevel=0.0024)
        cut([armour], [slab("dark", [(-0.1000 + k * 0.0150, 0.0760), (-0.0950 + k * 0.0150, 0.1080), (-0.0880 + k * 0.0150, 0.1080), (-0.0930 + k * 0.0150, 0.0760)], 0.0140, x=s * 0.0380, bevel=0.0012) for k in range(5)])
        cut([rear], [slab("dark", [(0.0450, 0.0700), (0.0450, 0.0980), (0.0520, 0.1050), (0.0820, 0.1050), (0.1040, 0.0940), (0.1040, 0.0700)], 0.0050, x=s * 0.0360, bevel=0.0010)])
        r = [armour, rear, slab("graphite", [(0.0480, 0.0730), (0.0480, 0.0970), (0.0530, 0.1020), (0.0810, 0.1020), (0.1010, 0.0920), (0.1010, 0.0730)], 0.0020, x=s * 0.0338, bevel=0.0006)]
        r += [box("cyan", (0.0012, 0.0160, 0.0036), (s * 0.0351, 0.0850, 0.0580 + k * 0.0080), 0.0003) for k in range(3)]
        r += lathe_dial(s)
        for z, y in ((-0.1080, 0.0720), (-0.1080, 0.1080), (-0.0080, 0.1090), (-0.0200, 0.0720)):
            r += screw((s * 0.0382, y, z), s, 0.0027)
        for z, y in ((0.0080, 0.0650), (0.1140, 0.0660), (0.0280, 0.1110), (0.1060, 0.1010)):
            r += screw((s * 0.0356, y, z), s, 0.0024)
        return r
    t += both(side)
    # a charge gauge on the back slope, screws round the vent
    a = -math.degrees(math.atan2(0.0160, 0.0350))
    t += [box("dark", (0.0360, 0.0030, 0.0170), (0, 0.1163, 0.1080), 0.0010, turn=(-a, 0, 0))] + [box("cyan", (0.0046, 0.0030, 0.0110), (-0.0120 + k * 0.0080, 0.1169, 0.1083), 0.0004, turn=(-a, 0, 0)) for k in range(4)]
    for x in (-0.0265, 0.0265):
        t += stud(x, 0.0660, 0.1328, 0.0022) + stud(x, 0.0900, 0.1328, 0.0022)
    # carry handle on top, the orange depth lock ahead of it
    t += [slab("rubber", [(-0.0700, 0.1480), (-0.0660, 0.1560), (0.0420, 0.1560), (0.0480, 0.1480), (0.0420, 0.1440), (-0.0640, 0.1440)], 0.0200, bevel=0.0040, segments=3),
          slab("graphite", [(-0.0860, 0.1200), (-0.0800, 0.1500), (-0.0680, 0.1540), (-0.0620, 0.1460), (-0.0660, 0.1200)], 0.0160, bevel=0.0030), slab("graphite", [(0.0480, 0.1200), (0.0400, 0.1460), (0.0460, 0.1540), (0.0560, 0.1500), (0.0680, 0.1200)], 0.0160, bevel=0.0030)]
    t += both(lambda s: screw((s * 0.0080, 0.1440, -0.0730), s, 0.0026) + screw((s * 0.0080, 0.1440, 0.0500), s, 0.0026))
    # nose: gearbox, orange lock ring, lit drive
    t += [round_("graphite", [(-0.1200, 0), (-0.1200, 0.0400), (-0.1230, 0.0425), (-0.1440, 0.0425), (-0.1470, 0.0395), (-0.1840, 0.0350), (-0.1840, 0)], 24)]
    ring = round_("orange", [(-0.1500, 0.0300), (-0.1500, 0.0415), (-0.1520, 0.0435), (-0.1660, 0.0435), (-0.1680, 0.0415), (-0.1680, 0.0300)], 24, True)
    cut([ring], [box("dark", (0.0050, 0.0050, 0.0110), (0.0445 * math.cos(a), AXIS + 0.0445 * math.sin(a), -0.1590), 0.0012) for a in (2 * math.pi * k / 8 for k in range(8))])
    t += [ring, slab("orange", [(-0.1530, 0.1250), (-0.1550, 0.1400), (-0.1630, 0.1400), (-0.1650, 0.1250)], 0.0100, bevel=0.0018)]
    t += [round_("cyan", [(-0.1830, 0), (-0.1830, 0.0315), (-0.1920, 0.0315), (-0.1920, 0)], 24), round_("graphite", [(-0.1910, 0), (-0.1910, 0.0350), (-0.1930, 0.0365), (-0.2010, 0.0365), (-0.2030, 0.0340), (-0.2030, 0)], 24)]
    t += [box("graphite", (0.0080, 0.0060, 0.0140), (0.0335 * math.cos(a), AXIS + 0.0335 * math.sin(a), -0.1880), 0.0014, turn=(0, 0, math.degrees(a))) for a in (math.pi * (k + 0.5) / 3 for k in range(6))]
    # side handle, left
    t += [lathe("graphite", [(-0.0380, 0), (-0.0380, 0.0130), (-0.0480, 0.0130), (-0.0500, 0.0110), (-0.0560, 0.0110), (-0.0560, 0)], at=(0, AXIS, -0.1330), axis="x", sides=16, closed=False),
          lathe("rubber", [(-0.0540, 0), (-0.0540, 0.0140), (-0.0560, 0.0160), (-0.0600, 0.0160)] + [q for k in range(4) for q in ((-0.0620 - k * 0.0165, 0.0140), (-0.0640 - k * 0.0165, 0.0152), (-0.0765 - k * 0.0165, 0.0152))] + [(-0.1290, 0.0152), (-0.1310, 0.0180), (-0.1370, 0.0180), (-0.1390, 0.0150), (-0.1390, 0)],
                at=(0, AXIS, -0.1330), axis="x", sides=16, closed=False)]
    # the core bit
    crown = round_("steel", [(-0.2350, 0.0215), (-0.2350, 0.0275), (-0.3380, 0.0275), (-0.3380, 0.0215)], 24, True)
    cut([crown], [box("dark", (0.0140, 0.0100, 0.0420), (0.0260 * math.cos(a), AXIS + 0.0260 * math.sin(a), -0.2850), 0.0040, turn=(0, 0, math.degrees(a) - 90)) for a in (2 * math.pi * k / 4 + 0.4 for k in range(4))])
    bit = [round_("steel", [(-0.2020, 0), (-0.2020, 0.0230), (-0.2160, 0.0230), (-0.2180, 0.0290), (-0.2360, 0.0290), (-0.2380, 0.0275), (-0.2380, 0)], 6), crown,
           round_("graphite", [(-0.2420, 0.0270), (-0.2420, 0.0295), (-0.2480, 0.0295), (-0.2480, 0.0270)], 24, True)]
    for k in range(10):
        a = 2 * math.pi * k / 10
        tooth = slab("edge", [(-0.3260, -0.0050), (-0.3440, -0.0050), (-0.3500, 0.0010), (-0.3440, 0.0050), (-0.3260, 0.0050)], 0.0082, bevel=0)
        tooth.data.transform(Matrix.Translation(b((0.0247 * math.cos(a), AXIS + 0.0247 * math.sin(a), 0))) @ Matrix.Rotation(-a, 4, "Y"))
        bit.append(tooth)
    bit.append(twisted("edge", -0.2360, -0.3440, 0.0085, 2.2, 0.40, 12, 0.0120, 10))
    return t, dict(grip=(0, 0.035, 0.030), muzzle=(0, AXIS, -0.3500)), bit


def lathe_dial(s):
    """The knob between the two shells."""
    at = (0, 0.0980, 0.0110)
    return [lathe("graphite", [(s * 0.0290, 0), (s * 0.0290, 0.0120), (s * 0.0370, 0.0120), (s * 0.0385, 0.0105), (s * 0.0385, 0)], at=at, axis="x", sides=20, closed=False),
            lathe("steel", [(s * 0.0380, 0), (s * 0.0380, 0.0070), (s * 0.0400, 0.0062), (s * 0.0400, 0)], at=at, axis="x", sides=16, closed=False), box("dark", (0.0006, 0.0100, 0.0016), (s * 0.0402, 0.0980, 0.0110), 0)]


def crude():
    """Crude Drill, the first tool, made by hand from scrap: 0.49 m along -Z. A bare rusty motor clamped to a bent plate, open gears, loose cells under an orange strap, a taped pipe for a grip, a twisted square bar for a bit. Nodes `grip` (where the right hand holds it), `muzzle` (the bar's tip), `bit` (gear, chuck and bar, turned by the client about the working axis)."""
    # grip: a pipe in tape, raked; a wood screw of a trigger
    a = math.radians(13)
    lean = Matrix.Translation(b((0, 0.0300, 0.0300))) @ Matrix.Rotation(math.pi / 2 + a, 4, "X")
    grip = [haft("rust", [(-0.0480, 0.0125, 0.0150), (0.0600, 0.0125, 0.0150)], 18, 2.0), wrap(-0.0400, 0.0480, 0.0178, 0.0145, 0.0011, squash=(0.92, 1.14), sides=18)]
    for o in grip:
        o.data.transform(lean)
    t = grip + [slab("steel", [(0.0010, 0.0560), (-0.0060, 0.0420), (-0.0100, 0.0300), (-0.0060, 0.0290), (-0.0010, 0.0400), (0.0060, 0.0560)], 0.0100, bevel=0.0010)]
    # the plate everything is clamped to, bent up at the front
    plate = slab("hull", [(-0.1130, 0.0480), (-0.1130, 0.0525), (0.1120, 0.0525), (0.1120, 0.0480)], 0.0620, bevel=0.0010)
    cut([plate], [rod("dark", 0.03, 0.07, 0.0036, (x, 0, z), "y", 0, 12) for x in (-0.0240, 0.0240) for z in (0.0980, 0.0820, -0.0400)])
    end = facing("hull", [(-0.0400, 0.0480), (-0.0430, 0.1150), (-0.0300, 0.1300), (0.0240, 0.1300), (0.0360, 0.1180), (0.0340, 0.0480)], -0.1120, 0.0045, 0.0010)
    cut([end], [rod("dark", -0.10, -0.12, 0.0036, (x, y, 0), "z", 0, 12) for x, y in ((-0.0300, 0.1080), (0.0260, 0.1180))])
    t += [plate, end]
    # the motor
    can = round_("rust", [(-0.0700, 0), (-0.0700, 0.0270), (-0.0680, 0.0300), (0.0880, 0.0300), (0.0900, 0.0270), (0.0900, 0)], 32)
    cut([can], [slab("dark", [(z, AXIS - 0.012), (z, AXIS + 0.012), (z + 0.010, AXIS + 0.012), (z + 0.010, AXIS - 0.012)], 0.10, bevel=0.0020) for z in (-0.0580,)])
    t += [can, round_("steel", [(-0.0820, 0), (-0.0820, 0.0200), (-0.0790, 0.0290), (-0.0690, 0.0325), (-0.0640, 0.0325), (-0.0640, 0)], 32), round_("steel", [(0.0840, 0), (0.0840, 0.0325), (0.0900, 0.0325), (0.0990, 0.0270), (0.1010, 0.0110), (0.1080, 0.0110), (0.1080, 0)], 32),
          round_("copper", [(-0.0590, 0), (-0.0590, 0.0275), (-0.0470, 0.0275), (-0.0470, 0)], 24)]
    for k in range(18):       # cooling fins
        q = 2 * math.pi * (k + 0.5) / 18
        if -2.2 < math.atan2(math.sin(q), math.cos(q)) < -0.95:
            continue
        t.append(box("rust", (0.0022, 0.0075, 0.0760), (0.0320 * math.cos(q), AXIS + 0.0320 * math.sin(q), 0.0300), 0.0006, turn=(0, 0, 90 - math.degrees(q))))
    for q in (0.6, 2.54, 3.75, 5.7):       # through bolts
        x, y = 0.0290 * math.cos(q), AXIS + 0.0290 * math.sin(q)
        t += [rod("steel", 0.0890, 0.0950, 0.0045, (x, y, 0), "z", 0.0008, 6), rod("steel", -0.0820, -0.0690, 0.0030, (x, y, 0), "z", 0.0006, 8)]
    # two hose clamps round motor and plate
    for z in (-0.0220, 0.0800):
        loop = [(0.0365 * math.cos(q), AXIS + 0.0365 * math.sin(q)) for q in (math.radians(-35 + 250 * k / 18) for k in range(19))]
        loop = [(0.0330, 0.0450), *loop, (-0.0330, 0.0450)]
        band = facing("steel", loop + [(x * 0.965, y + (0.0025 if y < 0.05 else -0.0003)) for x, y in loop[::-1]], z, 0.0100, 0.0003)
        t += [band, box("steel", (0.0660, 0.0022, 0.0100), (0, 0.0460, z), 0.0005), box("steel", (0.0130, 0.0080, 0.0140), (0.0080, AXIS + 0.0395, z), 0.0016), rod("steel", 0.0130, 0.0210, 0.0034, (0, AXIS + 0.0405, z), "x", 0.0006, 6)]
    # loose cells on the left, strapped
    for k, y in enumerate((0.0660, 0.0860, 0.1060)):
        x = -0.0470 if k != 1 else -0.0500
        t += [round_("graphite", [(-0.0360, 0), (-0.0360, 0.0085), (-0.0350, 0.0095), (0.0300, 0.0095), (0.0310, 0.0085), (0.0310, 0)], 18, y=y, x=x), round_("steel", [(-0.0370, 0), (-0.0370, 0.0088), (-0.0340, 0.0099), (-0.0310, 0.0099), (-0.0310, 0)], 18, y=y, x=x),
              round_("steel", [(0.0300, 0), (0.0300, 0.0045), (0.0335, 0.0045), (0.0335, 0)], 12, y=y, x=x)]
    strap = [(-0.0300, 0.0540), (-0.0480, 0.0545), (-0.0585, 0.0640), (-0.0615, 0.0860), (-0.0585, 0.1080), (-0.0480, 0.1175), (-0.0300, 0.1180)]
    t += [facing("orange", curve(strap, 16) + inset(curve(strap, 16), 0.0018)[::-1], -0.0030, 0.0160, 0.0004)]
    # wires, a bare switch on top
    t += [pipe("copper", [(-0.0470, 0.1060, 0.0320), (-0.0480, 0.1140, 0.0480), (-0.0330, 0.1270, 0.0520), (-0.0080, 0.1310, 0.0420)], 0.0022, 16, 6), pipe("rubber", [(-0.0470, 0.0660, 0.0320), (-0.0520, 0.0680, 0.0620), (-0.0440, 0.0800, 0.1020), (-0.0200, 0.0860, 0.1120), (0, AXIS, 0.1070)], 0.0024, 18, 6),
          pipe("rubber", [(0.0080, 0.1310, 0.0420), (0.0280, 0.1290, 0.0200), (0.0340, 0.1180, -0.0420), (0.0260, 0.1050, -0.0610), (0.0180, 0.0980, -0.0560)], 0.0022, 18, 6)]
    t += [box("steel", (0.0340, 0.0030, 0.0300), (0, 0.1245, 0.0400), 0.0008), box("graphite", (0.0200, 0.0100, 0.0220), (0, 0.1300, 0.0400), 0.0020), rod("steel", 0.1340, 0.1390, 0.0045, (0, 0, 0.0400), "y", 0.0008, 6), rod("steel", 0.1380, 0.1490, 0.0024, (0, 0, 0.0410), "y", 0.0008, 10)]
    for x, z in ((-0.0135, 0.0290), (0.0135, 0.0510)):
        t.append(rod("steel", 0.1255, 0.1280, 0.0030, (x, 0, z), "y", 0.0005, 6))
    # weld beads where the end plate meets the base
    t += [rod("steel", 0.0515, 0.0545, 0.0034, (-0.0330 + k * 0.0055, 0, -0.1085), "y", 0.0012, 7) for k in range(12)]
    # small gear on the motor's shaft, offset below the big one
    t += [gear("steel", 0.0150, 9, -0.1230, 0.0120, 0.0300, 0.1130, 0.3), rod("steel", -0.1080, -0.1320, 0.0050, (0.0300, 0.1130, 0), "z", 0.0010, 10)]
    big = gear("rust", 0.0310, 20, -0.1230, 0.0100, 0, AXIS)
    cut([big], [rod("dark", -0.11, -0.14, 0.0055, (0.0175 * math.cos(q), AXIS + 0.0175 * math.sin(q), 0), "z", 0, 14) for q in (2 * math.pi * k / 5 for k in range(5))])
    # chuck: a pipe with three bolts screwed in; the bar twisted hot
    bit = [big, round_("steel", [(-0.1080, 0), (-0.1080, 0.0080), (-0.1290, 0.0080), (-0.1290, 0.0150), (-0.1360, 0.0150), (-0.1360, 0.0190), (-0.1380, 0.0205), (-0.1900, 0.0205), (-0.1920, 0.0185), (-0.1920, 0)], 24)]
    for k in range(3):
        q = 2 * math.pi * k / 3 + 0.5
        bolt_ = rod("steel", 0.0190, 0.0290, 0.0060, (0, 0, 0), "x", 0.0010, 6)
        bolt_.data.transform(Matrix.Translation(b((0, AXIS, -0.1700))) @ Matrix.Rotation(-q, 4, "Y"))
        bit.append(bolt_)
    bit += [round_("steel", [(-0.1890, 0), (-0.1890, 0.0165), (-0.1960, 0.0140), (-0.1960, 0)], 12),
            twisted("rust", -0.1900, -0.3080, 0.0118, 1.1, 0.30, 26, 0, 16, 4), slab("edge", [(-0.2980, AXIS - 0.0080), (-0.3080, AXIS - 0.0165), (-0.3330, AXIS - 0.0165), (-0.3365, AXIS - 0.0140), (-0.3340, AXIS - 0.0045), (-0.3500, AXIS), (-0.3340, AXIS + 0.0045), (-0.3365, AXIS + 0.0140), (-0.3330, AXIS + 0.0165), (-0.3080, AXIS + 0.0165), (-0.2980, AXIS + 0.0080)], 0.0060, bevel=0.0014)]
    return t, dict(grip=(0, 0.035, 0.030), muzzle=(0, AXIS, -0.3500)), bit


def cutter():
    """Plasma Cutter, the TOOL item that opens wrecks: 0.39 m along -Z, a torch with a gas cell on its back, heat shield, copper nozzle with a lit throat and a stand-off guide, stub handle on the right. Nodes `grip` (where the right hand holds it), `muzzle` (the nozzle's tip)."""
    z = 0.060
    t = pistol(z) + [slab("graphite", raked([(-0.0215, -0.0440), (0.0235, -0.0440), (0.0245, -0.0520), (0.0200, -0.0560), (-0.0180, -0.0560), (-0.0225, -0.0520)], (z, 0.0300)), 0.0330, bevel=0.0030)]
    frame = slab("graphite", [(-0.1480, 0.0660), (-0.1480, 0.1040), (-0.1380, 0.1140), (0.0720, 0.1140), (0.0880, 0.1020), (0.0880, 0.0700), (0.0760, 0.0540), (-0.0300, 0.0520), (-0.0500, 0.0600), (-0.1380, 0.0600)], 0.0560, bevel=0.0060, segments=3)
    t.append(frame)

    def side(s):
        shell = slab("enamel", [(-0.1300, 0.0680), (-0.1300, 0.1000), (-0.1220, 0.1080), (0.0620, 0.1080), (0.0780, 0.0960), (0.0780, 0.0760), (0.0660, 0.0640), (-0.0260, 0.0610), (-0.0420, 0.0680)], 0.0090, x=s * 0.0290, bevel=0.0026)
        cut([shell], [slab("dark", [(-0.1160, 0.0770), (-0.1160, 0.0950), (-0.1110, 0.1000), (-0.0480, 0.1000), (-0.0380, 0.0900), (-0.0380, 0.0770)], 0.0070, x=s * 0.0340, bevel=0.0012),
                      *[slab("dark", [(0.0220 + k * 0.0100, 0.0750), (0.0260 + k * 0.0100, 0.0980), (0.0310 + k * 0.0100, 0.0980), (0.0270 + k * 0.0100, 0.0750)], 0.0120, x=s * 0.0340, bevel=0.0009) for k in range(4)]])
        r = [shell, slab("graphite", [(-0.1130, 0.0800), (-0.1130, 0.0930), (-0.1090, 0.0970), (-0.0500, 0.0970), (-0.0410, 0.0880), (-0.0410, 0.0800)], 0.0020, x=s * 0.0310, bevel=0.0006), slab("cyan", [(-0.1060, 0.0862), (-0.1060, 0.0908), (-0.0540, 0.0908), (-0.0540, 0.0862)], 0.0014, x=s * 0.0322, bevel=0.0004)]
        r += [box("graphite", (0.0020, 0.0070, 0.0020), (s * 0.0326, 0.0885, q), 0.0004) for q in (-0.0930, -0.0800, -0.0670)]
        for q, y in ((-0.1230, 0.0740), (-0.1200, 0.1030), (0.0060, 0.1010), (0.0060, 0.0690), (0.0710, 0.0850)):
            r += screw((s * 0.0335, y, q), s, 0.0024)
        return r
    t += both(side)
    back = facing("enamel", [(-0.0200, 0.0640), (-0.0200, 0.0940), (-0.0150, 0.0990), (0.0150, 0.0990), (0.0200, 0.0940), (0.0200, 0.0640)], 0.0880, 0.0050, 0.0014)
    cut([back], [box("dark", (0.0220, 0.0030, 0.0080), (0, 0.0690 + k * 0.0060, 0.0905), 0.0009) for k in range(3)])
    t += [back, box("dark", (0.0200, 0.0060, 0.0010), (0, 0.0910, 0.0906), 0.0003)] + [box("cyan", (0.0038, 0.0034, 0.0010), (-0.0060 + k * 0.0060, 0.0910, 0.0910), 0.0003) for k in range(3)]
    for x in (-0.0155, 0.0155):
        t += stud(x, 0.0680, 0.0906, 0.0020) + stud(x, 0.0900, 0.0906, 0.0020)
    # gas cell on the back, two steel straps, a valve
    y = 0.1330
    t += [round_("graphite", [(-0.0920, 0), (-0.0920, 0.0110), (-0.0860, 0.0185), (-0.0780, 0.0215), (0.0480, 0.0215), (0.0560, 0.0190), (0.0600, 0.0130), (0.0600, 0)], 32, y=y), box("graphite", (0.0260, 0.0200, 0.1100), (0, 0.1140, -0.0150), 0.0030)]
    t += [round_("enamel", [(-0.0440, 0.0205), (-0.0440, 0.0221), (0.0140, 0.0221), (0.0140, 0.0205)], 32, True, y=y)]
    for q in (-0.0580, 0.0280):
        t += [round_("steel", [(q - 0.0050, 0.0200), (q - 0.0050, 0.0232), (q + 0.0050, 0.0232), (q + 0.0050, 0.0200)], 32, True, y=y)] + both(lambda s: [box("steel", (0.0060, 0.0190, 0.0100), (s * 0.0210, 0.1200, q), 0.0012)])
    t += [round_("steel", [(-0.0900, 0), (-0.0900, 0.0070), (-0.1080, 0.0070), (-0.1080, 0)], 6, y=y)]
    t += [lathe("orange", [(0.1390, 0), (0.1390, 0.0110), (0.1410, 0.0130), (0.1470, 0.0130), (0.1490, 0.0110), (0.1490, 0)], at=(0, 0, -0.1010), axis="y", sides=8, closed=False)]
    t += [pipe("rubber", [(0, 0.1330, -0.1060), (0, 0.1330, -0.1260), (0, 0.1270, -0.1480), (0, 0.1120, -0.1600), (0, 0.1000, -0.1650)], 0.0050, 14, 10)]
    # nose: shield, ceramic, copper, the lit throat
    shield = round_("graphite", [(-0.1480, 0), (-0.1480, 0.0440), (-0.1500, 0.0455), (-0.1545, 0.0455), (-0.1560, 0.0435), (-0.1560, 0)], 40)
    cut([shield], [box("dark", (0.0070, 0.0050, 0.0300), (0.0360 * math.cos(a), AXIS + 0.0360 * math.sin(a), -0.1520), 0.0016, turn=(0, 0, math.degrees(a) - 90)) for a in (2 * math.pi * (k + 0.5) / 12 for k in range(12))])
    t += [shield, round_("steel", [(-0.1550, 0), (-0.1550, 0.0270), (-0.1570, 0.0285), (-0.1700, 0.0285), (-0.1720, 0.0270), (-0.1720, 0)], 8)]
    for k in range(4):
        q = -0.1740 - k * 0.0075
        t.append(round_("graphite", [(q, 0.0100), (q, 0.0245 - k * 0.0012), (q - 0.0036, 0.0245 - k * 0.0012), (q - 0.0036, 0.0100)], 28, True))
    t += [round_("steel", [(-0.1700, 0), (-0.1700, 0.0160), (-0.2060, 0.0150), (-0.2060, 0)], 24), round_("cyan", [(-0.2035, 0), (-0.2035, 0.0186), (-0.2085, 0.0184), (-0.2085, 0)], 28),
          round_("enamel", [(-0.2080, 0), (-0.2080, 0.0200), (-0.2100, 0.0212), (-0.2280, 0.0200), (-0.2420, 0.0155), (-0.2420, 0)], 32),
          round_("copper", [(-0.2410, 0.0060), (-0.2410, 0.0140), (-0.2540, 0.0135), (-0.2600, 0.0100), (-0.2760, 0.0085), (-0.2780, 0.0070), (-0.2780, 0.0042), (-0.2600, 0.0042)], 28, True), round_("cyan", [(-0.2700, 0.0045), (-0.2700, 0)], 20)]
    guide = [(0.0190, -0.2140), (0.0215, -0.2400), (0.0190, -0.2700), (0.0085, -0.2920), (0, -0.2980)]
    t += [pipe("steel", [(s * x, AXIS + 0.0010, q) for x, q in guide], 0.0021, 16, 8) for s in (-1, 1)]
    # stub handle, right
    t += [lathe("graphite", [(0.0320, 0), (0.0320, 0.0125), (0.0400, 0.0125), (0.0420, 0.0100), (0.0480, 0.0100), (0.0480, 0)], at=(0, AXIS, -0.0200), axis="x", sides=20, closed=False),
          lathe("rubber", [(0.0460, 0), (0.0460, 0.0125), (0.0480, 0.0142)] + [q for k in range(4) for q in ((0.0560 + k * 0.0110, 0.0142), (0.0570 + k * 0.0110, 0.0128), (0.0588 + k * 0.0110, 0.0128), (0.0598 + k * 0.0110, 0.0142))] + [(0.1030, 0.0142), (0.1050, 0.0120), (0.1050, 0)],
                at=(0, AXIS, -0.0200), axis="x", sides=24, closed=False)]
    return t, dict(grip=(0, 0.035, z), muzzle=(0, AXIS, -0.3000)), []


def breach():
    """Breach Kit, opens a locked vehicle: 0.39 m along -Z. Four magnetic feet on a frame hold a core drill square to the door; a lit screen and a code probe on a lead do the rest. Nodes `grip` (where the right hand holds it), `muzzle` (the drill's tip)."""
    z = 0.060
    t = pistol(z) + [slab("graphite", raked([(-0.0215, -0.0440), (0.0235, -0.0440), (0.0245, -0.0520), (0.0200, -0.0560), (-0.0180, -0.0560), (-0.0225, -0.0520)], (z, 0.0300)), 0.0330, bevel=0.0030)]
    body = slab("graphite", [(-0.1300, 0.0540), (-0.1300, 0.1160), (-0.1200, 0.1240), (0.0300, 0.1240), (0.0820, 0.1000), (0.0880, 0.0900), (0.0880, 0.0640), (0.0760, 0.0520), (-0.1200, 0.0460)], 0.0720, bevel=0.0060, segments=3)
    t.append(body)

    def side(s):
        shell = slab("enamel", [(-0.1200, 0.0580), (-0.1200, 0.1060), (-0.1120, 0.1140), (0.0240, 0.1140), (0.0660, 0.0950), (0.0660, 0.0700), (0.0560, 0.0600), (-0.1120, 0.0540)], 0.0080, x=s * 0.0370, bevel=0.0026)
        cut([shell], [slab("dark", [(-0.1020, 0.0680), (-0.1020, 0.0980), (-0.0960, 0.1040), (-0.0460, 0.1040), (-0.0400, 0.0980), (-0.0400, 0.0680)], 0.0070, x=s * 0.0420, bevel=0.0012)]
            + [slab("dark", [(0.0100 + k * 0.0110, 0.0700), (0.0140 + k * 0.0110, 0.0940), (0.0195 + k * 0.0110, 0.0940), (0.0155 + k * 0.0110, 0.0700)], 0.0120, x=s * 0.0420, bevel=0.0010) for k in range(4)])
        r = [shell]
        for i in range(3):                      # key pad
            for k in range(4):
                r.append(box("cyan" if (i, k) == (1, 2) else "rubber", (0.0030, 0.0072, 0.0092), (s * 0.0396, 0.0755 + i * 0.0105, -0.0905 + k * 0.0130), 0.0009))
        for q, y in ((-0.1130, 0.0610), (-0.1130, 0.1060), (0.0040, 0.1070), (0.0040, 0.0630), (0.0590, 0.0820)):
            r += screw((s * 0.0410, y, q), s, 0.0026)
        return r
    t += both(side)
    # screen on the sloping back, toward the one who holds it
    slope = math.degrees(math.atan2(0.0240, 0.0520))
    t += [box("graphite", (0.0580, 0.0100, 0.0480), (0, 0.1150, 0.0560), 0.0024, turn=(slope, 0, 0)), box("dark", (0.0500, 0.0100, 0.0400), (0, 0.1158, 0.0564), 0.0010, turn=(slope, 0, 0))]
    n = (math.sin(math.radians(slope)), math.cos(math.radians(slope)))
    for x, d, w in ((-0.0120, -0.0120, 0.0180), (-0.0080, -0.0040, 0.0260), (-0.0140, 0.0040, 0.0140), (-0.0060, 0.0120, 0.0300)):
        t.append(box("cyan", (w, 0.0010, 0.0036), (x, 0.1158 + 0.0052 * n[1] - d * n[0], 0.0564 + 0.0052 * n[0] + d * n[1]), 0.0002, turn=(slope, 0, 0)))
    t += [lathe("red", [(0, 0.0045), (0.0040, 0.0040), (0.0055, 0.0020), (0.0055, 0)], at=(0.0180, 0.1190, 0.0520), axis="y", sides=14, closed=False)]
    # an orange lever arms it, on top
    t += [slab("graphite", [(-0.0700, 0.1200), (-0.0660, 0.1360), (-0.0420, 0.1360), (-0.0380, 0.1200)], 0.0240, bevel=0.0024), slab("orange", [(-0.0620, 0.1300), (-0.0560, 0.1420), (0.0050, 0.1480), (0.0220, 0.1440), (0.0220, 0.1390), (0.0040, 0.1400), (-0.0460, 0.1300)], 0.0150, bevel=0.0022)]
    t += both(lambda s: screw((s * 0.0120, 0.1310, -0.0540), s, 0.0034))
    # the frame: a cross with a magnet on each arm
    r0, arm = 0.0720, []
    for k in range(4):
        q = math.pi * (k / 2 + 0.25)
        for d, e in ((-0.62, 0.0400), (-0.150, r0), (0.150, r0), (0.62, 0.0400)):
            arm.append((e * math.cos(q + d), AXIS + e * math.sin(q + d)))
    cross = facing("graphite", arm, -0.1500, 0.0140, 0.0030)
    cut([cross], [rod("dark", -0.13, -0.17, 0.0270, (0, AXIS, 0), "z", 0, 32)])
    t += [cross, facing("enamel", [(x * 0.90, AXIS + (y - AXIS) * 0.90) for x, y in arm], -0.1405, 0.0080, 0.0020)]
    for k in range(4):
        q = math.pi * (k / 2 + 0.25)
        x, y = 0.0620 * math.cos(q), AXIS + 0.0620 * math.sin(q)
        t += [round_("steel", [(-0.1300, 0), (-0.1300, 0.0060), (-0.1700, 0.0060), (-0.1700, 0)], 14, x=x, y=y), round_("rubber", [(-0.1640, 0)] + [w for j in range(4) for w in ((-0.1640 - j * 0.0060, 0.0095), (-0.1670 - j * 0.0060, 0.0125))] + [(-0.1880, 0.0095), (-0.1880, 0)], 16, x=x, y=y),
              round_("graphite", [(-0.1870, 0), (-0.1870, 0.0150), (-0.1890, 0.0190), (-0.2010, 0.0190), (-0.2030, 0.0175), (-0.2030, 0)], 20, x=x, y=y), round_("steel", [(-0.2025, 0), (-0.2025, 0.0160), (-0.2070, 0.0155), (-0.2070, 0.0070), (-0.2050, 0.0060), (-0.2050, 0)], 16, x=x, y=y),
              round_("cyan", [(-0.1935, 0.0180), (-0.1935, 0.0195), (-0.1965, 0.0195), (-0.1965, 0.0180)], 24, True, x=x, y=y), rod("steel", -0.1250, -0.1310, 0.0085, (x, y, 0), "z", 0.0012, 6)]
    # the drill in the middle
    t += [round_("graphite", [(-0.1280, 0), (-0.1280, 0.0265), (-0.1780, 0.0265), (-0.1800, 0.0245), (-0.1800, 0)], 32), round_("cyan", [(-0.1795, 0), (-0.1795, 0.0215), (-0.1840, 0.0215), (-0.1840, 0)], 28), round_("steel", [(-0.1835, 0), (-0.1835, 0.0225), (-0.1855, 0.0240), (-0.2080, 0.0240), (-0.2240, 0.0140), (-0.2240, 0)], 28),
          twisted("edge", -0.2200, -0.3000, 0.0115, 1.6, 0.40, 22, 0.0130)]
    # the probe, clipped to the left side, and its lead
    t += [haft("graphite", [(-0.1080, 0.0060, 0.0060, 0.0460), (-0.1060, 0.0085, 0.0085, 0.0460), (-0.0500, 0.0085, 0.0085, 0.0460), (-0.0480, 0.0060, 0.0060, 0.0460)], 16), rod("copper", -0.1060, -0.1300, 0.0028, (0, 0.0460, 0), "z", 0.0010, 10)]
    for o in t[-2:]:
        o.data.transform(Matrix.Translation(b((-0.0450, 0.0020, 0))))
    t += [box("steel", (0.0120, 0.0040, 0.0080), (-0.0420, 0.0570, q), 0.0012) for q in (-0.0900, -0.0620)] + [box("steel", (0.0020, 0.0200, 0.0080), (-0.0545, 0.0490, q), 0.0006) for q in (-0.0900, -0.0620)]
    t += [pipe("rubber", [(-0.0450, 0.0480, -0.0490), (-0.0450, 0.0420, -0.0250), (-0.0470, 0.0330, 0.0050), (-0.0420, 0.0370, 0.0350), (-0.0340, 0.0560, 0.0450), (-0.0320, 0.0640, 0.0450)], 0.0030, 20, 8)]
    return t, dict(grip=(0, 0.035, z), muzzle=(0, AXIS, -0.3000)), []


ITEMS = {"tool.drill": drill, "tool.drill.mk2": mk2, "tool.drill.crude": crude, "tool.cutter": cutter, "tool.breach": breach}


def main():
    """parts.build() with one more mesh on the same atlas: the part that turns."""
    args = sys.argv[sys.argv.index("--") + 1:]
    for item in args[1:] or ITEMS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        made, nodes, bit = ITEMS[item]()
        objs = []
        for name, group in ((item, made), ("bit", bit)):
            if not group:
                continue
            bi.activate(*group)
            bpy.ops.object.join()
            o = bpy.context.object
            o.name = o.data.name = name
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
            o.modifiers.new("tri", "TRIANGULATE")
            bpy.ops.object.modifier_apply(modifier="tri")
            objs.append(o)
        bi.unwrap(objs, 0.003)
        bake(objs)
        if bit:
            at = b((0, AXIS, 0))
            objs[1].data.transform(Matrix.Translation(-at))
            objs[1].location, objs[1].parent = at, objs[0]
        for name, at in nodes.items():
            e = bpy.data.objects.new(name, None)
            bpy.context.collection.objects.link(e)
            e.location, e.parent = b(at), objs[0]
        bpy.ops.object.select_all(action="SELECT")
        out = os.path.abspath(os.path.join(args[0], item.replace(".", "_") + ".glb"))
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_image_format="JPEG", export_jpeg_quality=90,
                                  export_apply=True, export_animations=False)
        print("ITEM", json.dumps(dict(id=item, file=out, tris=sum(bi.tris(o) for o in objs), source="tools/bpy/tools.py", description=" ".join(ITEMS[item].__doc__.split()))))


if __name__ == "__main__":
    main()
