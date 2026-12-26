"""The two cases of the supply war (docs/FRONTIER-WAR.md) in the neutral look (docs/visual/ITEM_SET.md): what a garrison
gets, and what a mine sends. Both are 0.60 x 0.40 m and 0.36 m high from one to the next, so they stack crosswise on a
truck bed, mixed too: the feet of one stand in the corner cups of the one below. They are told apart by shape and
colour: supply is shut, white with an orange lid; raw is an open crate of brown timber, heaped with rock.

art/tools/items.sh freight items freight.supply freight.raw
NOICON=1 art/tools/items.sh freight items freight.supply.load freight.raw.load      the same on a truck's bed, up to 96 at once

Metres, +Y up, the broad side to -X, where the icon's camera stands. Base at the origin.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parts  # noqa: E402
from materials import chunk, loft, put, ready, wire  # noqa: E402
from parts import box, build, cut, rod, slab  # noqa: E402

parts.PATCHY = True
parts.PAINTS["timber"] = ((0.36, 0.235, 0.125), (0.50, 0.37, 0.22), 0.0, 0.82, 0.78, 300, 0.6)
parts.PAINTS["cast"] = ((0.115, 0.113, 0.112), (0.36, 0.34, 0.32), 0.80, 0.55, 0.38, 260, 0.6)
L, W, STEP = 0.600, 0.400, 0.360             # z, x, and y from one case to the next


def corners(mat, high):
    """Four posts with a foot below and a cup above; they alone carry the case on top."""
    t = []
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (W / 2 - 0.026), sz * (L / 2 - 0.026)
            t += [box("rubber", (0.040, 0.016, 0.040), (x, 0.008, z), 0.004),
                  box(mat, (0.052, high - 0.012, 0.052), (x, 0.012 + (high - 0.012) / 2, z), 0.008)]
            cup = box("steel", (0.056, 0.020, 0.056), (x, high - 0.004, z), 0.003)
            cut([cup], [box("dark", (0.043, 0.030, 0.043), (x, high + 0.013, z), 0)])
            t.append(cup)
    return t


def handle(z, y, s, mat="graphite"):
    """A bar in a recess at an end, for two hands."""
    return [box("dark", (0.170, 0.062, 0.004), (0, y, z), 0.0010), rod(mat, -0.080, 0.080, 0.0090, (0, y + 0.004, z + s * 0.016), "x", 0.002, 12)] + \
           [box(mat, (0.016, 0.040, 0.030), (k * 0.080, y, z + s * 0.010), 0.003) for k in (-1, 1)]


def supply():
    """Supply case: a shut white hard case with an orange lid, graphite corner posts, ribbed sides, two steel latches over a black seal, bar handles and a card with three bars. Stacks on its corners. Base at the origin, up +Y, 0.60 m long, 0.40 m wide and 0.37 m tall."""
    t = corners("graphite", STEP)
    t += [loft("enamel", [(0.020, W - 0.050, L - 0.050, 0.020), (0.032, W - 0.026, L - 0.026, 0.024), (0.244, W - 0.022, L - 0.022, 0.024), (0.250, W - 0.030, L - 0.030, 0.022)], 3),
          loft("rubber", [(0.246, W - 0.034, L - 0.034, 0.020), (0.262, W - 0.034, L - 0.034, 0.020)], 3),
          loft("orange", [(0.258, W - 0.030, L - 0.030, 0.022), (0.264, W - 0.018, L - 0.018, 0.026), (0.300, W - 0.018, L - 0.018, 0.026), (0.332, W - 0.056, L - 0.056, 0.030), (0.336, W - 0.066, L - 0.066, 0.030)], 3)]
    for z in (-0.150, 0, 0.150):                # ridges of the lid
        t.append(box("orange", (W - 0.110, 0.012, 0.070), (0, 0.338, z), 0.005))
    for s in (-1, 1):
        x = s * (W / 2 - 0.011)
        for z in (-0.222, -0.196, 0.196, 0.222):        # ribs, beside the card
            t.append(box("enamel", (0.014, 0.190, 0.013), (x, 0.138, z), 0.004))
        t.append(box("graphite", (0.010, 0.020, L - 0.110), (x, 0.040, 0), 0.003))
        for z in (-0.120, 0.120):               # latches over the seal
            t += [box("graphite", (0.012, 0.036, 0.062), (x, 0.222, z), 0.003), box("steel", (0.018, 0.076, 0.044), (x + s * 0.007, 0.256, z), 0.004),
                  box("graphite", (0.020, 0.012, 0.054), (x + s * 0.004, 0.296, z), 0.003)]
        t += [box("graphite", (0.008, 0.116, 0.176), (x, 0.126, 0), 0.003), box("enamel", (0.004, 0.100, 0.160), (x + s * 0.004, 0.126, 0), 0.0010)]
        for i, w in enumerate((0.124, 0.124, 0.070)):      # three bars: stores
            t.append(box("graphite", (0.002, 0.016, w), (x + s * 0.0064, 0.154 - 0.028 * i, 0 if i < 2 else s * 0.027), 0))
        t += handle(s * (L / 2 - 0.012), 0.180, s)
    return t


def raw():
    """Raw freight: an open bin of dark steel, slatted with rough timber between its corner posts, heaped with rust-red and green ore, a sawn beam and a bent pipe; a white tag on the frame. Stacks on its corners. Base at the origin, up +Y, 0.60 m long, 0.40 m wide and 0.37 m tall."""
    r = random.Random(4)
    t = corners("cast", STEP)
    t += [box("cast", (W - 0.050, 0.014, L - 0.050), (0, 0.028, 0), 0.003)]
    for s in (-1, 1):
        x, z = s * (W / 2 - 0.018), s * (L / 2 - 0.018)
        for y, h in ((0.036, 0.034), (0.252, 0.026)):                                   # the frame
            t += [box("cast", (0.022, h, L - 0.070), (x, y, 0), 0.003), box("cast", (W - 0.070, h, 0.022), (0, y, z), 0.003)]
        for i in range(3):                                                                  # the slats
            y = 0.085 + 0.062 * i
            t += [box("timber", (0.014, 0.046, L - 0.080), (x - s * 0.002, y, 0), 0.003, (0, 0, r.uniform(-1, 1))), box("timber", (W - 0.080, 0.046, 0.014), (0, y, z - s * 0.002), 0.003)]
        for k in (-0.095, 0.095):                                                          # straps over them
            t.append(box("cast", (0.008, 0.214, 0.030), (x + s * 0.010, 0.144, k), 0.002))
            t += [rod("steel", 0, s * 0.007, 0.0065, (x + s * 0.012, y, k), "x", 0.002, 8) for y in (0.085, 0.147, 0.209)]
        t += [box("cast", (0.024, 0.030, 0.026), (e, 0.268, z), 0.003) for e in (-0.070, 0.070)] + [rod("cast", -0.082, 0.082, 0.0090, (0, 0.284, z), "x", 0.002, 12)]
    t += [box("enamel", (0.008, 0.070, 0.090), (-W / 2 - 0.002, 0.196, 0.190), 0.003), box("dark", (0.002, 0.010, 0.060), (-W / 2 - 0.0065, 0.210, 0.190), 0), box("dark", (0.002, 0.010, 0.040), (-W / 2 - 0.0065, 0.190, 0.200), 0)]
    # the load: a bed of small rock, and a few big ones that stay under the next case's floor
    t.append(box("dark", (W - 0.054, 0.150, L - 0.054), (0, 0.110, 0), 0))
    for i in range(4):
        for j in range(3):
            size = [r.uniform(0.122, 0.146) for _ in range(3)]
            t.append(chunk("verdigris" if (i, j) in ((0, 1), (3, 0)) else "rust", (size[0], 0.130 + 0.030 * r.random(), size[2]), (-0.097 + 0.097 * j, 0.165, -0.192 + 0.128 * i), 40 + i * 3 + j, 12, 0.05, 0.10, (0, r.uniform(0, 180), 0), 230, 60, 0.05))
    t += put([box("timber", (0.052, 0.052, 0.430), (0, 0, 0), 0.004)], (0.050, 0.296, 0.030), (3, 24, 14))
    t += [wire("steel", [(-0.090, 0.262, -0.160), (-0.092, 0.312, -0.130), (-0.080, 0.324, -0.060), (-0.050, 0.322, 0.040), (-0.030, 0.300, 0.110)], 0.0150, 9)]
    return t


def posts(mat):
    return [box(mat, (0.052, STEP + 0.004, 0.052), (sx * (W / 2 - 0.026), (STEP + 0.004) / 2, sz * (L / 2 - 0.026)), 0) for sx in (-1, 1) for sz in (-1, 1)]


def supply_load():
    """The supply case as it is drawn on a truck's bed, many at once: few triangles, the same measures."""
    t = posts("graphite")
    t += [box("enamel", (W - 0.026, 0.226, L - 0.026), (0, 0.133, 0), 0), box("rubber", (W - 0.036, 0.016, L - 0.036), (0, 0.254, 0), 0),
          loft("orange", [(0.260, W - 0.020, L - 0.020, 0.026), (0.300, W - 0.020, L - 0.020, 0.026), (0.340, W - 0.066, L - 0.066, 0.030)], 1)]
    for s in (-1, 1):
        x, z = s * (W / 2 - 0.011), s * (L / 2 - 0.012)
        t += [box("steel", (0.020, 0.080, 0.050), (x, 0.254, k), 0) for k in (-0.120, 0.120)]
        t += [box("graphite", (0.008, 0.116, 0.176), (x, 0.126, 0), 0), box("enamel", (0.004, 0.100, 0.160), (x + s * 0.004, 0.126, 0), 0)]
        t += [box("graphite", (0.002, 0.016, w), (x + s * 0.0064, 0.154 - 0.028 * i, 0 if i < 2 else s * 0.027), 0) for i, w in enumerate((0.124, 0.124, 0.070))]
        t += [box("dark", (0.170, 0.062, 0.004), (0, 0.180, z), 0), box("graphite", (0.176, 0.018, 0.018), (0, 0.184, z + s * 0.014), 0)]
    return t


def raw_load():
    """The crate of raw freight as it is drawn on a truck's bed, many at once: few triangles, the same measures."""
    r = random.Random(4)
    t = posts("cast") + [box("dark", (W - 0.050, 0.170, L - 0.050), (0, 0.105, 0), 0)]
    for s in (-1, 1):
        x, z = s * (W / 2 - 0.018), s * (L / 2 - 0.018)
        for y, h in ((0.036, 0.034), (0.252, 0.026)):
            t += [box("cast", (0.022, h, L - 0.070), (x, y, 0), 0), box("cast", (W - 0.070, h, 0.022), (0, y, z), 0)]
        for i in range(3):
            y = 0.085 + 0.062 * i
            t += [box("timber", (0.014, 0.046, L - 0.080), (x - s * 0.002, y, 0), 0), box("timber", (W - 0.080, 0.046, 0.014), (0, y, z - s * 0.002), 0)]
        t += [box("cast", (0.008, 0.214, 0.030), (x + s * 0.010, 0.144, k), 0) for k in (-0.095, 0.095)]
    t.append(box("enamel", (0.008, 0.070, 0.090), (-W / 2 - 0.002, 0.196, 0.190), 0))
    for i in range(3):
        for j in range(2):
            t.append(chunk("verdigris" if (i, j) == (0, 1) else "rust", (0.170, 0.140 + 0.030 * r.random(), 0.180), (-0.080 + 0.160 * j, 0.165, -0.175 + 0.175 * i), 60 + i * 2 + j, 9, 0.03, 0.05, (0, r.uniform(0, 180), 0), 44, 60, 0.05))
    t += put([box("timber", (0.052, 0.052, 0.430), (0, 0, 0), 0)], (0.050, 0.296, 0.030), (3, 24, 14))
    return t


ITEMS = {"freight.supply": ready(supply), "freight.raw": ready(raw), "freight.supply.load": ready(supply_load), "freight.raw.load": ready(raw_load)}

if __name__ == "__main__":
    build(ITEMS, __file__, {i: 512 if i.endswith(".load") else 1024 for i in ITEMS}, views=dict.fromkeys(ITEMS, "38 28"))
