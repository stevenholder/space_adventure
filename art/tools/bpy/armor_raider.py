"""What people make for themselves: the Raider set (scavenged, rusting plate on
leather, trophies of bone; lopsided on purpose), the forged iron breastplate,
and the Scout pack."""
import math

from mathutils import Vector

from armor_bulwark import RIDGE, ROLL, keel, rivets
from armor_fit import BELLY
from armor_kit import LIP, PAD, PLAIN, STEP, THIN, Part
from armor_scout import neck_sleeve, pouch


def fang(p, base, out, down, length, r, mat="bone", n=6):
    """A curved tooth or horn: from `base` along `out`, bending to `down`."""
    base, out, down = Vector(base), Vector(out).normalized(), Vector(down).normalized()
    path, rs, q = [base], [r], base
    m = 5
    for i in range(1, m + 1):
        t = i / m
        q = q + (out * (1 - t) + down * t).normalized() * length / m
        path.append(q)
        rs.append(max(0.0012, r * (1 - t ** 1.4)))
    p.rod(path, rs, mat, n)


def helmet(fit):
    """A skull cap of riveted scrap: four panels under crossed iron bands, a
    brow band with a nose guard, cheek flaps, a leather neck flap, two horns,
    one of them broken."""
    F = fit.head
    p = Part("helmet_raider", "head")
    p.plate(F, (24, 204), (-86, 86), 0.0005, 0.002, "leather", "leather", THIN, nu=14, nv=12, flange=0)
    for s in (1, -1):
        p.plate(F, (100, 196), (4 * s, 76 * s), 0.004, 0.005, "rust", "rust", PLAIN, nu=7, nv=5, corner=0.006, flange=0)
        p.plate(F, (34, 104), (4 * s, 76 * s), 0.0055, 0.005, "rust", "rust", PLAIN, nu=5, nv=5, corner=0.006, flange=0)
    # Bands: over the crown, across it, round the brow.
    p.plate(F, (30, 200), (-8, 8), 0.0105, 0.004, "iron", "trim", PLAIN, nu=14, nv=1, flange=0)
    for s in (1, -1):
        p.plate(F, (96, 110), (7 * s, 78 * s), 0.0105, 0.0035, "iron", "trim", PLAIN, nu=1, nv=6, flange=0)
        rivets(p, F, [(103, b * s) for b in (18, 34, 50, 66)], 0.0140, 0.0055)
        rivets(p, F, [(42, 22 * s), (60, 60 * s), (150, 62 * s), (188, 30 * s)], 0.0100, 0.005)
    rivets(p, F, [(a, 0) for a in (58, 80, 126, 150, 174)], 0.0145, 0.0055)
    p.plate(F, (24, 38), (-80, 80), 0.0095, 0.0055, "rust", "trim", ROLL, nu=1, nv=14, flange=0.004)
    rivets(p, F, [(31, b) for b in (-62, -40, 40, 62)], 0.0150, 0.0055)
    p.plate(F, (-13, 30), (-6, 6), 0.0075, 0.006, "rust", "trim", RIDGE, nu=4, nv=2, corner=0.006, bulge=lambda s, q: 0.006 * (1 - abs(2 * q - 1)) - 0.014 * (1 - s))
    # A patch over the left brow, wired on.
    p.plate(F, (44, 82), (-24, -58), 0.0105, 0.004, "iron", "trim", PLAIN, nu=3, nv=3, corner=(0.004, 0.018, 0.010, 0.022), flange=0)
    rivets(p, F, [(50, -30), (50, -52), (76, -30), (75, -50)], 0.0145, 0.0042)
    for s in (1, -1):
        p.plate(F, (-40, 34), (62 * s, 80 * s), 0.0075, 0.005, "rust" if s > 0 else "leather", "trim", PLAIN, nu=5, nv=2, corner=0.010)
        p.plate(F, (-18, -8), (60 * s, 82 * s), 0.0130, 0.0025, "leather", "leather", THIN, nu=1, nv=2, flange=0)
    # The neck flap: strips of leather.
    for k in range(5):
        b = -56 + 28 * k
        p.plate(F, (194, 236 + 5 * (k % 2)), (b - 13, b + 13), 0.004 + 0.003 * (k % 2), 0.004, "leather", "leather", PAD, nu=3, nv=2, corner=(0.002, 0.010, 0.010, 0.002), flange=0.004)
    for s in (1, -1):
        o, x, y, z = F.frame(82, 58 * s, 0.009)
        p.disc((o, x, y, z), 0.031, 0.009, "iron", 10, 0.004, "leather")
        side = Vector((s, 0, 0))
        fang(p, o + z * 0.004, side * 0.9 + z * 0.5 + Vector((0, 0.25, 0)), Vector((s * 0.12, 0.35, 1)), 0.165 if s > 0 else 0.085, 0.0225, n=8)
        if s < 0:                                                # the stump, bound with wire
            p.disc((o + (side * 0.9 + z * 0.5).normalized() * 0.026, *F.frame(82, 58 * s, 0)[1:]), 0.0200, 0.010, "metal", 8, 0.003)
    return [p]


def suit(fit):
    """A leather harness with a slab of plate bolted over the heart side, a
    patch across it, a string of teeth, a spiked shoulder on the left, hide
    wraps on the right."""
    F = fit.torso
    out = []
    p = Part("chest", "spine_03")
    st = Part("chest_strap", "spine_03")      # named so a body build lifts it off the skin with the plates
    under = lambda s: max(0, math.sin(math.pi * min(max((abs(360 * s - 180) - 58) / 90, 0), 1)))       # it narrows below the arm
    st.plate(F, (-180, 180), (0.545, 0.665), 0.0055, 0.004, "leather", "leather", THIN, nu=26, nv=1, flange=0,
             shape=lambda s, q: (0, -0.034 * q * under(s)), bulge=lambda s, q: 0.003 * under(s))
    fit.ride(st, 0, lambda q: fit.flank(q, 62, 145))
    p.plate(F, (-24, 66), (0.500, 0.900), 0.0070, 0.0075, "rust", "trim", ROLL, flange=0, nu=6, nv=4, corner=(0.050, 0.016, 0.060, 0.020),
            shape=lambda s, q: (0.010 * math.sin(9 * q), 0.007 * math.sin(11 * s)))
    p.plate(F, (-2, 50), (0.525, 0.665), 0.0125, 0.0045, "iron", "trim", PLAIN, nu=3, nv=2, corner=(0.006, 0.026, 0.010, 0.018))
    p.plate(F, (16, 60), (0.770, 0.815), 0.0125, 0.003, "accent", "trim", THIN, nu=3, nv=1, corner=(0.002, 0.014, 0.004, 0.010))
    rivets(p, F, [(3, 0.545), (44, 0.550), (3, 0.645), (46, 0.645)], 0.0170, 0.0062)
    rivets(p, F, [(-14, 0.72), (-6, 0.86), (56, 0.72), (38, 0.875), (-15, 0.55)], 0.0125, 0.0062)
    p.plate(F, (-64, -28), (0.565, 0.645), 0.0080, 0.004, "iron", "trim", PLAIN, nu=2, nv=1, corner=0.012, flange=0)
    p.buckle(F.frame(-36, 0.605, 0.0120), 0.048, 0.036)
    # Crossed straps, shoulder to ribs, over front and back.
    for a0, a1 in ((-34, 34), (180 + 40, 180 - 40)):
        path = [F.at(a0 + (a1 - a0) * t, 0.86 - 0.33 * t, 0.0205 if a0 < 0 else 0.0060) for t in (k / 8 for k in range(9))]
        nrm = [F.normal(a0 + (a1 - a0) * t, 0.86 - 0.33 * t) for t in (k / 8 for k in range(9))]
        if a0 > 0:
            p.strip(path, nrm, 0.050, 0.005, "leather")
    for a in (-28, 152, 208):
        p.disc(F.frame(a, 0.62, 0.0070), 0.016, 0.006, "metal", 10, 0.002, "trim")
    # Teeth on a cord across the open side.
    cord = [(-62 + 9.5 * k, 0.800 - 0.065 * math.sin(math.pi * k / 6)) for k in range(7)]
    p.rod([F.at(a, b, 0.0065) for a, b in cord], 0.0026, "leather", 5)
    for k, (a, b) in enumerate(cord[1:-1]):
        o, _, _, z = F.frame(a, b, 0.0065)
        fang(p, o, Vector((0, 0, -1)) + z * 0.25, Vector((0, 0, -1)) - z * 0.1, 0.044 + 0.014 * (k % 2), 0.0092)
    path, nrm = fit.over_shoulder(-0.106, 0.0075, h=0.0095, tuck=0.004, front=(0.87,))
    fit.shoulder_strap(st, path, nrm, 0.052, 0.005, "leather")
    path, nrm = fit.over_shoulder(0.106, 0.0075, h=0.0095, tuck=0.004, front=(0.640, 0.695, 0.750, 0.80))      # the open side: down to the band
    fit.shoulder_strap(st, path, nrm, 0.042, 0.005, "leather", soft=path[4].z)
    out += [p, st]

    # A plate for the back, cut from a door.
    p = Part("back", "spine_03")
    p.plate(F, (136, 226), (0.44, 0.84), 0.0085, 0.006, "rust", "trim", ROLL, nu=6, nv=3, corner=(0.016, 0.044, 0.030, 0.012), shape=lambda s, q: (0, 0.008 * math.sin(8 * s)))
    p.plate(F, (150, 212), (0.52, 0.59), 0.0130, 0.004, "iron", "trim", PLAIN, nu=4, nv=1, corner=0.006)
    rivets(p, F, [(156, 0.555), (206, 0.555), (146, 0.78), (214, 0.78), (146, 0.47), (214, 0.50)], 0.0135, 0.006)
    out.append(p)

    W = fit.waist                                       # the torso field swells over a chest
    p = Part("abs_band", "spine_02", fit.of_skin)     # leather gives with the waist; what is riveted on does not
    p.plate(W, (-180, 180), (0.255, 0.335), 0.0045, 0.0035, "leather", "leather", THIN, nu=26, nv=1, flange=0)
    out.append(p)
    p = Part("abs_strap", "spine_02")
    p.bone = BELLY["abs_hi"]
    p.plate(W, (-50, -8), (0.215, 0.375), 0.0075, 0.005, "rust", "trim", PLAIN, nu=4, nv=2, corner=(0.020, 0.010, 0.014, 0.006), flange=0.004)
    p.plate(W, (0, 34), (0.235, 0.385), 0.0075, 0.0045, "iron", "trim", PLAIN, nu=3, nv=2, corner=(0.008, 0.020, 0.006, 0.014), flange=0.004)
    rivets(p, W, [(-44, 0.30), (-14, 0.34), (5, 0.27), (28, 0.35)], 0.0120, 0.0052)
    out.append(p)

    D, A = fit.shoulder["l"], fit.arm["l"]
    p = Part("pauldron_l", "upperarm_l")
    low, top = (((p.home, 1 - k), ("clavicle_l", k)) for k in (0.15, 0.55))
    p.plate(A, (-86, 86), (0.36, 0.60), 0.008, 0.006, "rust", "trim", ROLL, nu=7, nv=1, corner=(0.030, 0.010, 0.020, 0.012), shape=lambda s, q: (0, 0.008 * math.sin(9 * s) * q))
    p.bone = low
    p.plate(D, (42, 88), (-66, 66), 0.006, 0.007, "rust", "trim", RIDGE, nu=3, nv=8, corner=(0.024, 0.010, 0.010, 0.030), shape=lambda s, q: (0.006 * math.sin(10 * q) * (1 - s), 0))
    p.bone = top
    p.plate(D, (76, 146), (-66, 66), 0.014, 0.009, "rust", "trim", ROLL, nu=4, nv=8, corner=(0.012, 0.030, 0.034, 0.012))
    p.plate(D, (84, 120), (-58, -14), 0.0215, 0.004, "iron", "trim", PLAIN, nu=2, nv=3, corner=(0.006, 0.016, 0.006, 0.016))
    rivets(p, D, [(90, -50), (114, -46), (90, -20), (114, -20), (84, 52), (134, 40)], 0.0240, 0.0062)
    for a, b, n in ((104, 30, 0.075), (122, 4, 0.085), (126, -34, 0.060)):
        o, x, y, z = D.frame(a, b, 0.0190)
        p.disc((o, x, y, z), 0.0165, 0.008, "iron", 8, 0.004)
        fang(p, o + z * 0.004, z, z + Vector((-0.5, 0, 0.5)), n, 0.0125)
    p.bone = p.home
    p.plate(A, (76, 284), (0.44, 0.53), 0.004, 0.004, "leather", "leather", THIN, nu=7, nv=1, flange=0)
    fit.armscye(p, "l", "leather", a=(44, 142), b=62)
    out.append(p)

    # Hide wraps, right arm and both wrists.
    for side in ("r", "l"):
        A = fit.fore[side]
        p = Part("wrap_" + side, "lowerarm_" + side)
        for k in range(4):
            b = 0.30 + 0.125 * k
            p.plate(A, (-178, 178), (b, b + 0.135), 0.0035 + 0.0012 * (k % 2), 0.0035, "leather", "leather", PAD, nu=12, nv=1, flange=0, shape=lambda s, q, k=k: (0, 0.012 * math.sin(2 * math.pi * s + k)))
        if side == "r":
            p.plate(A, (-52, 40), (0.33, 0.72), 0.0095, 0.006, "rust", "trim", ROLL, nu=4, nv=2, corner=(0.018, 0.008, 0.024, 0.012), flange=0.004)
            rivets(p, A, [(-34, 0.40), (22, 0.40), (-30, 0.66), (20, 0.64)], 0.0140, 0.0048)
        out.append(p)
    return out


def legs(fit):
    """A broad belt with a bone clasp and trophies, hide flaps, one scrap cuisse, two odd knees."""
    F = fit.waist
    out = []
    c = F.along((0, 0, fit.pelvis.z + 0.060))
    w = 0.027 / F.L
    p = Part("belt", "pelvis")
    p.plate(F, (-180, 180), (c - w, c + w), 0.0040, 0.0045, "leather", "leather", THIN, nu=32, nv=1, flange=0)
    p.disc(F.frame(0, c, 0.0080), 0.025, 0.009, "iron", 12, 0.004, "bone")
    rivets(p, F, [(a, c) for a in (-24, 24, 60, 100, 140, 180, -140, -100, -60)], 0.0080, 0.0070)
    out.append(p)

    def hang(name, a, make):
        q = Part(name, "pelvis")
        make(q, fit.hang(a, c))
        out.append(q)

    def bag(q, f):
        o, x, y, z = f
        pouch(q, (o - y * 0.018, x, y, z), 0.070, 0.090, 0.036, "leather")

    def bones(q, f):
        o, x, y, z = f
        q.box((o - y * 0.010, x, y, z), 0.050, 0.030, 0.008, "leather", 0.005, 0.002, foot=True)
        for k, n in ((-1, 0.060), (0, 0.078), (1, 0.052)):
            fang(q, o + x * 0.016 * k - y * 0.020 + z * 0.004, -y + z * 0.15, -y - z * 0.15, n, 0.0072)
    hang("pouch", -120, bag)
    hang("pouch_side", 74, bones)
    hang("pouch_side", -74, bag)
    for side, s in (("r", 1), ("l", -1)):
        T, C = fit.thigh[side], fit.calf[side]
        p = Part("thigh_" + side, "thigh_" + side)
        if side == "r":
            p.plate(T, (-54, 88), (0.275, 0.69), 0.0060, 0.006, "rust", "trim", ROLL, nu=7, nv=4, corner=(0.050, 0.020, 0.020, 0.036), flange=0.005,
                    shape=lambda u, q: (0.006 * math.sin(9 * q), 0.012 * math.sin(7 * u) * q))
            p.plate(T, (0, 64), (0.40, 0.58), 0.0100, 0.0045, "iron", "trim", PLAIN, nu=3, nv=2, corner=(0.010, 0.024, 0.008, 0.018))
            rivets(p, T, [(8, 0.43), (56, 0.45), (8, 0.555), (54, 0.55)], 0.0145, 0.006)
            rivets(p, T, [(-38, 0.40), (-40, 0.62), (74, 0.34), (74, 0.64)], 0.0110, 0.006)
            for b in (0.35, 0.56):
                p.plate(T, (80, 312), (b, b + 0.070), 0.0045, 0.004, "leather", "leather", THIN, nu=9, nv=1, flange=0)
        else:
            for k in range(3):                                      # bound with hide
                b = 0.32 + 0.115 * k
                p.plate(T, (-178, 178), (b, b + 0.105), 0.0045, 0.004, "leather", "leather", PAD, nu=14, nv=1, flange=0, shape=lambda u, q, k=k: (0, 0.016 * math.sin(2 * math.pi * u + 2 * k)))
            p.plate(T, (20, 60), (0.36, 0.60), 0.0085, 0.0045, "iron", "trim", PLAIN, nu=2, nv=3, corner=(0.012, 0.004, 0.016, 0.008), flange=0.004)
            rivets(p, T, [(40, 0.39), (40, 0.57)], 0.0130, 0.006)
        out.append(p)
        p = Part("knee_" + side, "calf_" + side)
        p.plate(C, (-62, 62), (-0.10, 0.13), 0.0115, 0.006, "leather", "leather", PAD, nu=6, nv=2, corner=0.024, flange=0.005)
        p.plate(C, (-46, 46), (-0.105, 0.105), 0.0170, 0.009, "rust", "trim", ROLL, nu=5, nv=3, corner=0.030 if side == "r" else 0.018, flange=0.005, bulge=keel(0.010, 0.8))
        rivets(p, C, [(-34, 0.055), (34, 0.055), (-34, -0.05), (34, -0.05)], 0.0265, 0.0052)
        if side == "l":
            o, x, y, z = C.frame(0, 0.0, 0.0330)
            p.disc((o, x, y, z), 0.014, 0.006, "iron", 8, 0.003)
            fang(p, o + z * 0.003, z, z + Vector((0, 0, 0.8)), 0.045, 0.0105)
        p.plate(C, (54, 306), (0.045, 0.105), 0.005, 0.0035, "leather", "leather", THIN, nu=10, nv=1, flange=0)
        out.append(p)
        p = Part("shin_" + side, "calf_" + side)
        if side == "r":
            p.plate(C, (-58, 64), (0.20, 0.72), 0.0125, 0.006, "rust", "trim", ROLL, nu=6, nv=4, corner=(0.026, 0.018, 0.030, 0.014), flange=0.005, shape=lambda u, q: (0.006 * math.sin(8 * q), 0))
            p.plate(C, (-36, 30), (0.50, 0.62), 0.0170, 0.004, "iron", "trim", PLAIN, nu=3, nv=1, corner=0.008)
            rivets(p, C, [(-26, 0.56), (20, 0.56), (0, 0.27), (-44, 0.40), (48, 0.40)], 0.0205, 0.0055)
        else:
            for k in range(3):                                   # splints on hide
                p.plate(C, (-46 + 32 * k, -20 + 32 * k), (0.21 + 0.02 * (k % 2), 0.70 - 0.03 * k), 0.0125, 0.005, "iron" if k == 1 else "rust", "trim", PLAIN, nu=2, nv=4, corner=0.006, flange=0.004)
            p.plate(C, (-62, 62), (0.42, 0.50), 0.0170, 0.003, "leather", "leather", THIN, nu=6, nv=1, flange=0)
        for b in (0.42, 0.62):
            p.plate(C, (56, 304), (b, b + 0.07), 0.0045, 0.0035, "leather", "leather", THIN, nu=9, nv=1, flange=0)
        out.append(p)
    return out


def plate_iron(fit):
    """A forged cuirass: a breast with a keel and rolled edges, a waist lame
    and a fauld under it, a back plate, buckled straps at shoulder and side."""
    F = fit.torso
    p = Part("chest", "spine_03")
    st = Part("chest_strap", "spine_03")
    scoop = lambda s, q: (0, -0.034 * q * (1 - (2 * s - 1) ** 2) ** 2 + 0.014 * (1 - q) * (abs(2 * s - 1) - 1))
    p.plate(F, (-72, 72), (0.44, 0.92), 0.0100, 0.0095, "iron", "trim", ROLL, nu=12, nv=7, corner=(0.020, 0.020, 0.034, 0.034), shape=scoop, bulge=keel(0.013, 0.7), flange=0.006)
    for s in (1, -1):
        rivets(p, F, [(a * s, b) for a, b in ((62, 0.50), (64, 0.60), (64, 0.70), (24, 0.475), (44, 0.480))], 0.0180, 0.0065)
        k = len(st.v)
        for b in (0.455, 0.545):                                # clear of the armpit
            st.plate(F, (66 * s, 132 * s), (b, b + 0.055), 0.0070, 0.004, "leather", "leather", THIN, nu=5, nv=1, flange=0)
        st.buckle(F.frame(84 * s, 0.455 + 0.0275, 0.0100), 0.040, 0.034)
        fit.ride(st, k, lambda q: fit.flank(q, 70, 128, 12))
        path, nrm = fit.over_shoulder(-0.098 * s, 0.0075, h=0.0245, edge=0.88, tail=0.70, back=-0.076 * s)
        fit.shoulder_strap(st, path, nrm, 0.046, 0.005, "leather", fast=2)
        for i, j, t in ((-1, -2, 0.012), (-1, -2, 0.032)):              # riveted to the back plate
            y = (path[j] - path[i]).normalized()
            z = (nrm[i] - y * nrm[i].dot(y)).normalized()
            for x in (-0.013, 0.013):
                st.bolt((path[i] + y * t + z * 0.004 + z.cross(y) * x, y, z.cross(y), z), 0.0050, 0.003)
        o, z, y = path[0], nrm[0], (path[1] - path[0]).normalized()
        st.buckle((o + y * 0.018 + z * 0.0045, y, z.cross(y), z), 0.054, 0.034)
    out = [p, st, neck_sleeve(fit)]
    p = Part("back", "spine_03")
    p.plate(F, (124, 236), (0.40, 0.90), 0.0105, 0.0075, "iron", "trim", ROLL, nu=9, nv=5, corner=(0.030, 0.030, 0.060, 0.060), bulge=lambda s, q: 0.0, flange=0.006)
    rivets(p, F, [(180 + a * s, b) for s in (1, -1) for a, b in ((48, 0.55), (48, 0.67), (38, 0.45))], 0.0165, 0.0065)
    out.append(p)
    for name, b0, b1, w, lift in (("abs_hi", 0.315, 0.475, 52, 0.0060), ("abs_lo", 0.190, 0.345, 48, 0.0010)):
        p = Part(name, "spine_02" if name == "abs_hi" else "spine_01")
        p.bone = BELLY[name]
        p.plate(F, (-w, w), (b0, b1), 0.0045 + lift, 0.0070, "iron", "trim", ROLL, nu=10, nv=1, corner=(0.030, 0.030, 0.008, 0.008), bulge=keel(0.010, 0.7), flange=0.005,
                shape=lambda s, q: (0, 0.012 * (1 - q) * (abs(2 * s - 1) - 1)))
        rivets(p, F, [(a, b0 + 0.085) for a in (-42, -23, 23, 42)], 0.0110 + lift, 0.0060)
        out.append(p)
    return out


def pack(fit):
    """A framed pack: a tube frame on two pads, a hard case with a panel and
    straps, soft pouches either side, a bedroll on top, a lamp unit."""
    F = fit.torso
    B = 0.535
    z = F.A.z + F.L * B
    back = min(F.at(a, B + db, 0.034).y for a in (158, 169, 180, 191, 202) for db in (-0.15, -0.05, 0.05, 0.15, 0.25))
    X, Y, Z = Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0))      # as seen from behind
    at = lambda x, h, d: (Vector((-x, back - d, z + h)), X, Y, Z)
    p = Part("pack", "spine_03")
    # Frame: two uprights bent over the top, three bars, two pads to the back.
    for s in (1, -1):
        p.rod([Vector((s * 0.105, back - 0.014, z - 0.200)), Vector((s * 0.128, back - 0.010, z - 0.175)), Vector((s * 0.128, back - 0.010, z + 0.170)),
               Vector((s * 0.120, back - 0.030, z + 0.215)), Vector((s * 0.120, back - 0.085, z + 0.232))], 0.0085, "trim", 7)
        p.box((Vector((s * 0.062, back + 0.030, z - 0.005)), X, Y, Z), 0.062, 0.270, 0.032, "cloth", 0.014, 0.004, foot=True)
    for h in (-0.200, -0.02, 0.150):
        p.rod([Vector((-0.128 + 0.023 * (h < -0.1), back - 0.012, z + h)), Vector((0.128 - 0.023 * (h < -0.1), back - 0.012, z + h))], 0.0070, "trim", 6)
    # The case: a hard shell with a seam, a raised panel, corner guards.
    p.box(at(0, -0.018, 0.012), 0.246, 0.330, 0.078, "plate", 0.026, 0.010, foot=True, taper=0.004)
    p.box(at(0, -0.018, 0.040), 0.254, 0.338, 0.008, "trim", 0.028, 0.002)
    p.box(at(0, 0.030, 0.088), 0.176, 0.190, 0.014, "plate", 0.020, 0.005, taper=0.003)
    p.box(at(0, 0.030, 0.0995), 0.128, 0.138, 0.004, "trim", 0.014, 0.0012)
    for k in range(4):
        p.box(at(0, 0.078 - 0.022 * k, 0.1030), 0.096, 0.0085, 0.0035, "metal", 0, 0.001)
    p.box(at(0, -0.012, 0.1030), 0.050, 0.022, 0.0050, "accent", 0.005, 0.0015)
    for sx in (1, -1):
        for sy in (1, -1):
            p.bolt(at(0.072 * sx, 0.030 + 0.078 * sy, 0.1015), 0.0060, 0.0035)
            p.box(at(0.101 * sx, -0.018 + 0.142 * sy, 0.0870), 0.036, 0.040, 0.0060, "trim", 0.012, 0.002)
    # Compression straps down the case.
    for x in (0.103, -0.103):
        path = [Vector((x, back - d, z + h)) for h, d in ((0.146, 0.030), (0.142, 0.086), (0.125, 0.0945), (0.0, 0.0945), (-0.150, 0.0945), (-0.178, 0.086), (-0.184, 0.030))]
        nrm = [Vector(v).normalized() for v in ((0, 0, 1), (0, -0.7, 0.7), (0, -1, 0.1), (0, -1, 0), (0, -1, -0.1), (0, -0.7, -0.7), (0, 0, -1))]
        p.strip(path, nrm, 0.024, 0.0030)
        p.buckle((Vector((x, back - 0.0970, z - 0.055)), Y, -X, Z), 0.030, 0.032)
    # A pocket low on the case.
    pouch(p, at(0, -0.122, 0.088), 0.150, 0.088, 0.030)
    # Side pouches.
    for s in (1, -1):
        f = (Vector((s * 0.121, back - 0.050, z - 0.070)), Vector((0, s, 0)), Y, Vector((s, 0, 0)))
        pouch(p, f, 0.070, 0.150, 0.038)
    p.disc((Vector((0.146, back - 0.050, z + 0.018)), Vector((1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, 1))), 0.021, 0.075, "metal", 12, 0.006, "trim")      # a flask in the right one
    out = [p]
    p = Part("pack_roll", "spine_03")
    o = Vector((0, back - 0.062, z + 0.196))
    ring = lambda x, r, n=14: [o + Vector((x, math.sin(2 * math.pi * k / n) * r, math.cos(2 * math.pi * k / n) * r)) for k in range(n)]
    p.loft([ring(x, r) for x, r in ((-0.158, 0.020), (-0.160, 0.036), (-0.150, 0.043), (-0.09, 0.044), (-0.066, 0.041), (0.066, 0.041), (0.09, 0.044), (0.150, 0.043), (0.160, 0.036), (0.158, 0.020))], "cloth", ends=(True, True))
    for x in (0.078, -0.078):
        p.loft([ring(x - 0.012, 0.0425), ring(x - 0.012, 0.0460), ring(x + 0.012, 0.0460), ring(x + 0.012, 0.0425)], "strap")
        p.buckle((o + Vector((x, -0.0455, 0)), Y, -X, Z), 0.028, 0.026)
    out.append(p)
    p = Part("pack_cell", "spine_03")
    # The lamp unit stands on the left upright.
    c = Vector((-0.146, back - 0.030, z + 0.110))
    f = (c - Y * 0.045, Vector((1, 0, 0)), Vector((0, -1, 0)), Y)
    p.box(f, 0.040, 0.052, 0.092, "trim", 0.008, 0.004, foot=True)
    p.box((c + Y * 0.046, *f[1:]), 0.028, 0.038, 0.010, "metal", 0.006, 0.003)
    p.box((c - Vector((0.019, 0, 0)), Vector((0, 1, 0)), Y, Vector((-1, 0, 0))), 0.012, 0.060, 0.0040, "lamp", 0.004, 0.001)
    p.box((c - Vector((0, 0.025, 0)), X, Y, Z), 0.012, 0.060, 0.0040, "lamp", 0.004, 0.001)
    p.rod([c + Y * 0.050, c + Y * 0.130], [0.0032, 0.0018], "trim", 5)
    p.rod([c - Y * 0.040 + Vector((0, -0.010, 0)), c - Y * 0.075 + Vector((0, -0.014, 0)), c - Y * 0.090 + Vector((0.022, -0.02, 0))], 0.0045, "boot", 6)
    out.append(p)
    return out


SET = {"armor.helmet.raider": helmet, "armor.suit.raider": suit, "armor.legs.raider": legs,
       "armor.plate.iron": plate_iron, "pack.scout": pack}
